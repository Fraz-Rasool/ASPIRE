from Aspire_Debate.consensus_values import reconcile


def number(role, key, n, ref, **kw):
    row = dict(
        role=role,
        id=ref,
        metric=key,
        value=n,
        unit="units",
        period="month",
        geography="Pakistan",
        source="scenario",
        refs=[ref],
        kind="assumption",
    )
    return {**row, **kw}


def test_capacity_and_dissent():
    rows = {
        "marketing": [number("marketing", "demand", 100, "q")],
        "product": [number("product", "capacity", 70, "c")],
    }
    result = reconcile(rows, rows)
    assert result["capacity_checks"] == [
        dict(requested="q", capacity="c", feasible=70, shortfall=30)
    ]
    rows["product"].append(number("product", "capacity", 90, "other"))
    result = reconcile(rows, rows)
    assert result["review_required"] and not result["capacity_checks"]
    assert any(
        g["status"] == "conflict" and g["selected"] is None for g in result["groups"]
    )
    assert len(reconcile(rows, ["marketing"])["groups"]) == 1


def test_sources_and_priority():
    q = number("finance", "price", 50, "p", unit="money/unit", currency="PKR")
    rows = {
        "finance": [q, {**q, "kind": "calculation", "value": 10, "id": "x"}],
        "marketing": [{**q, "role": "marketing"}],
    }
    group = reconcile(rows, rows)["groups"][0]
    assert group["selected"]["value"] == 50 and group["dissent"]
    assert len(group["candidates"]) == 2
    assert len(group["candidates"][0]["roles"]) == 2
    rows["marketing"][0]["currency"] = "USD"
    assert len(reconcile(rows, rows)["groups"]) == 2


def test_fusion_keeps_vote_and_flags_shortfall():
    from Aspire_Debate.fusion import fuse
    from Aspire_Debate.tests.test_graph import sample

    job = sample(unanimous=True)
    state = dict(
        positions=job["inputs"]["positions"],
        check=dict(conflicts=[], detection_error=None),
        number=1,
        stop="consensus",
    )
    before = fuse(job, state)
    job["inputs"]["quantities"] = {
        "marketing": [number("marketing", "volume", 10, "q")],
        "product": [number("product", "capacity", 6, "c")],
    }
    after = fuse(job, state)
    assert before["agreement"] == after["agreement"]
    assert (
        after["review_required"]
        and after["numeric_consensus"]["capacity_checks"][0]["shortfall"] == 4
    )
