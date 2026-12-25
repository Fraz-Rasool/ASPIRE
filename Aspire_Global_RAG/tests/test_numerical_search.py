from Aspire_Global_RAG.numerical import searches, targets


def test_targeted_search_is_bounded():
    scope = {"geography": "Pakistan", "locations": ["lahore"]}
    scope["numeric_queries"] = targets(
        scope, {"title": "Test perfumes in Lahore", "description": "SecretBrand 55000"}
    )
    q = searches(scope, 0, [str(i) for i in range(8)])
    assert len(q) == 8 and "perfume lahore Pakistan" in q[6]
    assert "SecretBrand" not in str(q) and "55000" not in str(q)
    assert searches(scope, 1, []) != searches(scope, 0, [])
    assert "hours" in str(targets(scope, {"title": "AI invoicing software"}))
    assert targets({}, {"title": "Unknown project"}) == []


def test_only_direct_dated_quotes():
    from Aspire_Global_RAG.numerical import signals

    hit = dict(
        id="e",
        source_id="s",
        document_id="d",
        geography="Pakistan",
        published_at="2026-02-01",
        background=False,
        body_words=60,
        text="The phone is available in Pakistan for Rs. 47,999. Other items rose by Rs. 2,000.",
    )

    def extract(**changes):
        return signals([{**hit, **changes}], [], "2026-03-01", "Pakistan")

    assert [v["value"] for v in extract()] == [47999]
    assert not extract(geography="India") and not extract(background=True)
    assert not extract(body_words=10) and not extract(published_at="2026-05-01")
    assert not extract(text="Price tag of Rs. 2 million")
    assert not extract(context_only=True)


def test_scoped_series():
    from Aspire_Global_RAG.numerical import series_queries, signals

    scope = {"metrics": [], "numeric_queries": ["perfume Pakistan retail price"]}
    assert "perfume Selling Price" in series_queries(scope, 0)
    obs = dict(
        id="o",
        metric="Perfume Selling Price",
        period="2026-01",
        unit="PKR per unit",
        value=100,
        geography="Pakistan",
        background=False,
        provenance=dict(source_id="s", mapping_status="validated"),
        document_id="d",
    )
    assert signals([], [obs], "2026-02-02", "Pakistan")[0]["subject"] == "Perfume"
    assert not signals([], [dict(obs, period="2024-01")], "2026-02-02", "Pakistan")
