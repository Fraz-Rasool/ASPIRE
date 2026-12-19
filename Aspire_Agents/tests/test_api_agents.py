import uuid
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from contextlib import asynccontextmanager
from Aspire_Global_RAG import db, config
from Aspire_Agents.api import router


@pytest.mark.skipif(not db.DB, reason="PostgreSQL required")
def test_submission():
    import psycopg
    from psycopg.types.json import Jsonb
    from Aspire_Global_RAG.scenario import ROLES

    run = uuid.uuid4()
    policy = dict(
        mode=config.LLM_MODE, pin=config.PIN, evaluation=config.EVALUATION_MODE
    )
    output = dict(
        scenario=dict(scenario_id="test", title="Test", description="a" * 60),
        evidence=[],
        agent_contexts={r: dict(evidence_refs=[]) for r in ROLES},
        quality=dict(limited_evidence=True),
    )

    @asynccontextmanager
    async def lifespan(app):
        async with db.resources() as (pool, _):
            app.state.pool = pool
            yield

    app = FastAPI(lifespan=lifespan)
    app.include_router(router)
    with TestClient(app) as api, psycopg.connect(db.DB, autocommit=True) as c:
        c.execute(
            "INSERT INTO rag.runs(id,input,policy,status,deadline,output) VALUES(%s,'{}',%s,'complete',now(),%s)",
            (run, Jsonb(policy), Jsonb(output)),
        )
        try:
            headers = {"Idempotency-Key": str(uuid.uuid4())}

            def post(use=True):
                return api.post(
                    "/api/agents/runs",
                    json=dict(rag_run_id=str(run), use_playbooks=use),
                    headers=headers,
                )

            first = post()
            assert first.status_code == 202
            assert post().json() == first.json() and post(False).status_code == 409
            assert api.get(first.json()["url"]).json()["rag_run_id"] == str(run)
        finally:
            c.execute(
                "DELETE FROM agents.outputs WHERE run_id IN (SELECT id FROM agents.runs WHERE rag_run_id=%s)",
                (run,),
            )
            c.execute("DELETE FROM agents.runs WHERE rag_run_id=%s", (run,))
            c.execute("DELETE FROM rag.runs WHERE id=%s", (run,))
