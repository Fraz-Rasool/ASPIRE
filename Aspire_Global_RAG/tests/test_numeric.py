from Aspire_Global_RAG import graph


async def test_historical_series(monkeypatch):
    async def response(*args, **kwargs):
        return dict(
            observations=[
                dict(id="o", geography="Pakistan (17-city average)", period="2023-01")
            ],
            cutoff="2026-12-06T00:00:00+00:00",
            evidence=[],
            retrieval={},
        )

    monkeypatch.setattr(graph.ingestion, "retrieve", response)
    update = await graph.retrieve(
        dict(
            hits=[],
            trace=[],
            numbers=[],
            round=0,
            questions=[{"query": "wheat"}],
            scope=dict(
                domain="Food and Beverages",
                hard_geography=True,
                geography="Pakistan",
                metrics=["wheat"],
                anchors=["wheat"],
            ),
            covered=[],
            expansion="test",
        )
    )
    assert update["numbers"][0]["background"]


async def test_timeout_preserves_existing():
    update = await graph.retrieve(
        dict(
            deadline=1,
            cutoff="date",
            hits=[],
            trace=[],
            numbers=[],
            round=1,
            questions=[{}],
            scope=dict(geography=""),
            covered=[],
            expansion="",
        )
    )
    assert update["trace"][-1]["stage"] == "budget"
