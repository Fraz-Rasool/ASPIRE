from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from Aspire_Agents.adapter import packets
from Aspire_Agents.tests.test_tools import fixture
from Aspire_Global_RAG import db
from Aspire_Debate.api import router


@pytest.mark.skipif(not db.DB, reason="Needs PostgreSQL")
def test_post_and_inspect():
    parent, rag = uuid4(), uuid4()

    @asynccontextmanager
    async def lifespan(app):
        async with (
            db.resources() as (pool, _),
            pool.connection() as c,
            c.transaction(force_rollback=True),
        ):

            class Local:
                @asynccontextmanager
                async def connection(self):
                    yield c

            app.state.pool = Local()
            output = fixture()
            await c.execute(
                "INSERT INTO rag.runs(id,input,policy,status,deadline,output) VALUES(%s,'{}','{}','complete',now(),%s)",
                (rag, Jsonb(output)),
            )
            await c.execute(
                "INSERT INTO agents.runs(id,rag_run_id,policy,status,request_key,use_playbooks) VALUES(%s,%s,%s,'partial',%s,false)",
                (parent, rag, Jsonb({"mode": "free"}), str(parent)),
            )
            for role, p in list(packets(output).items())[:2]:
                result = {
                    "role": role,
                    "status": "limited",
                    "decision": {
                        "recommendation": "Pilot a batch",
                        "alternative": "Delay",
                        "claims": [],
                        "assumptions": [],
                        "constraint_checks": {},
                        "missing_inputs": [],
                        "confidence": 0.5,
                    },
                }
                await c.execute(
                    "INSERT INTO agents.outputs VALUES(%s,%s,%s,%s,now())",
                    (parent, role, Jsonb(result), Jsonb(p.model_dump())),
                )
            yield

    app = FastAPI(lifespan=lifespan)
    app.include_router(router)
    with TestClient(app) as client:

        def post(run):
            return client.post(
                "/api/debate/runs",
                json={"agent_run_id": str(run)},
                headers={"Idempotency-Key": str(parent)},
            )

        assert post(uuid4()).status_code == 404
        response = post(parent)
        assert response.status_code == 202 and post(parent).json() == response.json()
        row = client.get(response.json()["url"]).json()
        assert len(row["initial"]) == 2 and row["status"] == "queued"
