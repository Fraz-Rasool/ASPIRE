import asyncio, json
from .test_tools import fixture
from Aspire_Agents import worker, runner, adapter
from Aspire_Global_RAG.scenario import ROLES


def test_fanout_repair_and_resume(monkeypatch):
    calls = []
    results = {}

    async def fake(pool, run, op, *args, **kwargs):
        calls.append(op)
        await asyncio.sleep(0.01)
        assert len(calls) >= 3
        if "product" in op or op == "job-ceo-0":
            return "malformed"
        return json.dumps(
            dict(
                recommendation="Trial",
                alternative="Pause",
                claims=[],
                assumptions=[],
                constraint_checks={},
                missing_inputs=[],
                confidence=0.9,
            )
        )

    async def save(pool, job, r, p):
        results[r.role] = r

    monkeypatch.setattr(runner.llm_gateway, "complete", fake)
    monkeypatch.setattr(worker.store, "save", save)
    job = dict(
        id="job",
        rag_run_id="parent",
        policy=dict(mode="free"),
        attempts=1,
        output=fixture(),
    )
    asyncio.run(
        worker.build(None).ainvoke(
            dict(job=job, packets=adapter.packets(fixture()), done=["marketing"])
        )
    )
    assert len(calls) == 5 and "marketing" not in results
    assert results["product"].status == "failed"
    assert results["ceo"].decision.confidence == 0.6
    assert results["finance"].status == "limited"
