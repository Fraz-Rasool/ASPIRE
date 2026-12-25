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
