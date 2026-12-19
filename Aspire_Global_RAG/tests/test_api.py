import uuid

import pytest
from fastapi.testclient import TestClient

from Aspire_Global_RAG import db, server


@pytest.mark.skipif(not db.DB, reason="PostgreSQL required")
def test_run_and_repeat(monkeypatch):
    import time

    from Aspire_Agents import worker as agent_worker
    from Aspire_Debate import worker as debate_worker
    from Aspire_Global_RAG import ingestion, planning
    from Aspire_Global_RAG.evaluate import validate

    async def offline(*args):
        return None

    async def empty(*args, **kwargs):
        return dict(observations=[], evidence=[], cutoff="date", retrieval={})

    # This isolated RAG test must never claim live agent jobs in the shared local database.
    monkeypatch.setattr(agent_worker, "worker", offline)
    monkeypatch.setattr(debate_worker, "worker", offline)
    monkeypatch.setattr(planning, "complete", offline)
    monkeypatch.setattr(ingestion, "retrieve", empty)
    monkeypatch.setattr(server.cfg, "EXTERNAL", False)
    monkeypatch.setattr(server.cfg, "VERSION", "kb_pilot_v6")
    monkeypatch.setattr(server, "POLICY", dict(test=str(uuid.uuid4())))
    with TestClient(server.app) as api:
        body = dict(
            scenario_id="fixture",
            title="Perfume test",
            description="An example market scenario for an automated test only.",
        )
        path = "/api/global-rag/runs"
        headers = {"Idempotency-Key": str(uuid.uuid4())}
        assert api.post(path, json=body | dict(status="draft")).status_code == 422
        request = api.post(path, json=body, headers=headers).json()
        assert api.post(path, json=body, headers=headers).json() == request
        assert (
            api.post(
                path, json=body | dict(title="changed"), headers=headers
            ).status_code
            == 409
        )
        for _ in range(80):
            result = api.get(request["url"]).json()
            if result["status"] == "complete":
                break
            time.sleep(0.1)
        assert result["status"] == "complete", result
        validate(result["output"])
    import psycopg

    with psycopg.connect(db.DB) as c:
        for table in ["checkpoint_writes", "checkpoint_blobs", "checkpoints"]:
            c.execute(
                f"delete from checkpoints.{table} where thread_id=%s",
                (request["run_id"],),
            )
        c.execute("delete from rag.runs where id=%s", (request["run_id"],))
