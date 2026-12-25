import asyncio
import sys
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from Aspire_Global_RAG import db
from Aspire_Simulation.api import router
from Aspire_Simulation.contracts import Request


@pytest.mark.skipif(not db.DB, reason="Needs PostgreSQL")
def test_roundtrip(row, data):
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    rag, agent, debate = row["rag_run_id"], row["agent_run_id"], data["debate_run_id"]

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
            await c.execute(
                "INSERT INTO rag.runs(id,input,policy,status,deadline,output) VALUES(%s,'{}','{}','complete',now(),%s)",
                (rag, Jsonb({"scenario": row["scenario"]})),
            )
            await c.execute(
                "INSERT INTO agents.runs(id,rag_run_id,policy,status,request_key,use_playbooks) VALUES(%s,%s,'{}','partial',%s,false)",
                (agent, rag, str(agent)),
            )
            await c.execute(
                """INSERT INTO agents.debate_runs(id,agent_run_id,rag_run_id,request_key,policy,inputs,status,output)
              VALUES(%s,%s,%s,%s,'{}',%s,'complete',%s)""",
                (
                    debate,
                    agent,
                    rag,
                    str(debate),
                    Jsonb({"scenario": row["scenario"]}),
                    Jsonb(row["debate"]),
                ),
            )
            yield

    app = FastAPI(lifespan=lifespan)
    app.include_router(router)
    base = "/api/simulation/runs"
    with TestClient(app) as client:

        def post(body, key=str(debate)):
            return client.post(base, json=body, headers={"Idempotency-Key": key})

        body = Request(**data).model_dump(mode="json")
        response = post(body)
        assert response.status_code == 200, response.text
        saved = response.json()
        assert saved["outcome"]["overall"]["median"] == 70
        assert post(body).json() == saved
        assert client.get(base + "/" + saved["simulation_run_id"]).json() == saved
        assert post(dict(body, seed=17)).status_code == 409
        assert (
            post({"debate_run_id": str(debate)}, str(uuid4())).json()["status"]
            == "needs_inputs"
        )
        assert post({"debate_run_id": str(uuid4())}, str(uuid4())).status_code == 404
        assert post(dict(body, trials=100001)).status_code == 422
        assert client.get(base + "/" + str(uuid4())).status_code == 404
