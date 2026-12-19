from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from Aspire_Agents.adapter import packets
from Aspire_Agents.contracts import Result
from Aspire_Agents.tests.test_tools import fixture
from Aspire_Debate import recovery, worker
from Aspire_Debate.api import router
from Aspire_Global_RAG import db


@pytest.mark.skipif(not db.DB, reason="Needs PostgreSQL")
def test_post_and_inspect(monkeypatch):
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
            app.state.template = result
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

        async def retry(pool, request, packet, task):
            return Result.model_validate({**app.state.template, "role": packet.role})

        async def ask(*args):
            return '{"disputes":[],"verdicts":[]}'

        async def process():
            async with app.state.pool.connection() as c:
                job = await (
                    await c.execute(
                        """UPDATE agents.debate_runs SET owner=%s,status='running',attempts=1
                  WHERE id=%s RETURNING *""",
                        (uuid4(), row["id"]),
                    )
                ).fetchone()
            await worker.process(app.state.pool, job)

        monkeypatch.setattr(recovery.runner, "analyze", retry)
        monkeypatch.setattr(worker, "requester", lambda *args: ask)
        client.portal.call(process)
        complete = client.get(response.json()["url"]).json()
        assert complete["status"] == "complete"
        assert complete["recovery"] == {
            "product": "recovered",
            "marketing": "recovered",
        }
        assert len(complete["initial"]) == 4 and not complete["output"]["partial"]
        assert complete["output"]["review_required"]
        assert post(parent).json() == response.json()
        assert (
            client.post(
                "/api/debate/runs",
                json={"agent_run_id": str(parent), "retry_missing": False},
                headers={"Idempotency-Key": str(parent)},
            ).status_code
            == 409
        )
