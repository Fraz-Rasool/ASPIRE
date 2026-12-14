from Aspire_Global_RAG import external
from Aspire_Global_RAG.graph import relevant, row_match
from Aspire_Global_RAG.planning import interpret
from Aspire_Global_RAG.scenario import Scenario


def test_noise():
    scope = {"anchors": ["perfume", "fragrance"]}
    assert not relevant("[Cosmetics | Perfumes] general news", "New release", scope)
    assert not relevant("perfume", "Car perfume diffuser", scope)
    assert not row_match(
        {"label": "Expected Profit Margin"}, "Perfume prices increased"
    )
    assert row_match({"label": "Expected Profit Margin"}, "Profit margins increased")
    assert not relevant("skincare", "Skin cream", {"anchors": ["ski"]})


def test_mismatched_constraints():
    s = Scenario(
        title="Launch new perfumes",
        description="Assess the perfumes market in Pakistan for our new shop.",
        scenario_id="test",
        assumptions=[dict(id="a", label="Expected Profit Margin", value=5, unit="%")],
        constraints=[
            dict(id="c", label="Minimum Acceptable Profit Margin", value=10, unit="%")
        ],
    )
    info = interpret(s.model_dump())
    assert info["issues"] and info["geography"] == "Pakistan"
    assert info["domain"] == "Cosmetics"


async def test_external_bound(monkeypatch):
    from Aspire_Global_RAG import publishers

    monkeypatch.setattr(external.cfg, "LIVE_MODE", True)
    monkeypatch.setattr(external.cfg, "EXTERNAL", True)
    monkeypatch.setattr(external.cfg, "EVALUATION_MODE", False)

    async def empty(*args):
        for row in []:
            yield row

    calls = []

    async def fake(pool, run, i, query):
        calls.append(query)
        return [
            {"url": "https://example.org/news", "content": "untrusted snippet"}
        ] * 3, None

    async def review(pool, domain, item, scope):
        assert item is None

    monkeypatch.setattr(publishers, "cached", empty)
    monkeypatch.setattr(external, "search", fake)
    state = dict(
        run="sample",
        scope={"anchors": ["perfume"], "geography": "Pakistan"},
        hits=[],
        covered=[],
        trace=[],
    )
    result = await external.discover(None, state, review)
    assert (
        not result["hits"]
        and len(calls) == 2
        and len(result["trace"][0]["review"]) == 6
    )


def test_free_fail_closed(monkeypatch):
    from Aspire_Common.llm_gateway import routes

    monkeypatch.setenv("PAID_ROUTES", "invalid")
    assert all(not cap for _, _, cap in routes("free"))
