import uuid
from contextlib import asynccontextmanager

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from Aspire_Agents import store
from Aspire_Agents.api import router
from Aspire_Global_RAG import config, db
from Aspire_Global_RAG.scenario import ROLES


@pytest.mark.skipif(not db.DB, reason="PostgreSQL required")
def test_submission():
    run = uuid.uuid4()
    policy = {
        "mode": config.LLM_MODE,
        "pin": config.PIN,
        "evaluation": config.EVALUATION_MODE,
    }
    output = {
        "scenario": {"scenario_id": "test", "title": "Test", "description": "a" * 60},
        "evidence": [],
        "agent_contexts": {r: {"evidence_refs": []} for r in ROLES},
        "quality": {"limited_evidence": True},
    }

    @asynccontextmanager
    async def lifespan(app):
        # Uncommitted jobs are invisible to any locally running background worker.
        async with (
            db.resources() as (pool, _),
            pool.connection() as c,
            c.transaction(force_rollback=True),
        ):

            class Borrowed:
                @asynccontextmanager
                async def connection(self):
                    yield c

            app.state.pool = Borrowed()
            await c.execute(
                "INSERT INTO rag.runs(id,input,policy,status,deadline,output) VALUES(%s,'{}',%s,'complete',now(),%s)",
                (run, Jsonb(policy), Jsonb(output)),
            )
            yield
            await c.execute(
                "UPDATE agents.runs SET status='running',lease_until=now()-interval '1 minute',created='1970-01-01' WHERE rag_run_id=%s",
                (run,),
            )
            claimed = await store.claim(app.state.pool)
            assert claimed["rag_run_id"] == run and claimed["attempts"] == 1

    app = FastAPI(lifespan=lifespan)
    app.include_router(router)
    with TestClient(app) as api:
        headers = {"Idempotency-Key": str(uuid.uuid4())}

        def post(use=True):
            return api.post(
                "/api/agents/runs",
                json={"rag_run_id": str(run), "use_playbooks": use},
                headers=headers,
            )

        first = post()
        assert first.status_code == 202
        assert post().json() == first.json() and post(False).status_code == 409
        assert api.get(first.json()["url"]).json()["rag_run_id"] == str(run)
