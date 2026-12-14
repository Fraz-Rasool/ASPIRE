from Aspire_Global_RAG import graph, planning
from Aspire_Global_RAG.config import ROOT
from Aspire_Global_RAG.scenario import Scenario


async def test_negative(monkeypatch):
    async def empty(*a, **kw):
        return dict(observations=[], evidence=[], cutoff="date", retrieval={})

    async def offline(*a):
        return None

    async def package(s):
        return {"output": {"rounds": s["round"]}}

    monkeypatch.setattr(planning, "complete", offline)
    monkeypatch.setattr(graph.ingestion, "retrieve", empty)
    scenario = Scenario.model_validate_json(
        (ROOT / "Aspire_Global_RAG/examples/perfumes.json").read_text()
    ).model_dump()
    state = await graph.build(None, None, package).ainvoke(
        dict(run="test", scenario=scenario)
    )
    assert state["output"] == {"rounds": 3}
    assert not state["hits"] and state["scope"]["hard_geography"]
    assert graph.matches("fragrance", state["scope"])
    assert not graph.matches("skin cream", state["scope"])
