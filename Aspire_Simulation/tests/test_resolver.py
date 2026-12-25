from Aspire_Simulation.adapter import prepare, resolve
from Aspire_Simulation.contracts import Request
from Aspire_Simulation.service import run

from .conftest import value


def test_saved_automatic(row, data):
    row["debate"]["positions"]["product"] = {"stance": "pilot"}
    row["scenario"]["assumptions"] = [
        dict(
            id=str(i),
            label=label,
            custom=True,
            value=n,
            unit=unit,
            period="month",
            currency="PKR" if unit.startswith("money") else None,
        )
        for i, (label, n, unit) in enumerate(
            [
                ("Monthly Tasks", 60, "tasks"),
                ("Minutes Saved per Task", 12, "minutes/task"),
                ("Hourly Value", 500, "money/hour"),
                ("Monthly Adoption Cost", 2000, "money"),
                ("Monthly Savings Target", 3000, "money"),
            ]
        )
    ]
    data.update(model="adoption_savings", target=None, overrides={})
    r = run(prepare(Request(**data), resolve(row)))
    assert r.outcome.overall.median == 4000 and not r.prepared.illustrative
    assert r.prepared.sources["hours_saved"].startswith("M6:")
    del row["debate"]["positions"]["product"]
    assert prepare(Request(**data), resolve(row)).status == "needs_inputs"


def test_quote_and_benchmark_require_selection(row, data):
    row.update(
        geography="Pakistan",
        domain="Cosmetics",
        cutoff="2026-02-01",
        evidence=[
            dict(
                id="e",
                source_id="s",
                document_id="d",
                geography="Pakistan",
                published_at="2026-01-01",
                background=False,
                body_words=55,
                text="The bottle is priced at Rs. 200.",
            )
        ],
    )
    row["finance"]["benchmarks"] = [
        dict(
            id="b",
            Unit="%",
            Metric="Gross margin",
            Value="25",
            Domain="Cosmetics",
            Status="Historical",
            Sector="Proxy",
            Period="2024",
            Source="fixture",
            Locator="cell",
            Geography="Pakistan",
        )
    ]
    data.update(
        sales_unit="bottle",
        overrides=dict(volume=value(10, "units"), fixed_cost=value(100)),
    )
    context = resolve(row)
    assert prepare(Request(**data), context).status == "needs_inputs"
    data.update(input_refs={"price": context.candidates[0].id}, benchmark_id="b")
    result = run(prepare(Request(**data), context))
    assert result.outcome.overall.median == 400
    assert result.prepared.diagnostics[0]["value"] == 2
    assert len(result.prepared.conditional) >= 2
    context.benchmarks[0]["Geography"] = "Global"
    assert prepare(Request(**data), context).status == "needs_inputs"


def test_validated_observation(row, data):
    row.update(
        geography="Pakistan",
        cutoff="2026-02-01",
        observations=[
            dict(
                id="a",
                metric="Selling Price",
                value=10,
                unit="PKR per unit",
                geography="Pakistan",
                period="2026-01",
                document_id="d",
                background=False,
                provenance=dict(mapping_status="validated", source_id="s"),
            )
        ],
    )
    del data["overrides"]["price"]
    data["input_refs"] = {"price": "obs:a"}
    assert prepare(Request(**data), resolve(row)).drivers["price"].mode == 10
    row["observations"][0]["background"] = True
    assert prepare(Request(**data), resolve(row)).status == "needs_inputs"


def test_matched_market_prices(row, data):
    row.update(
        geography="Pakistan",
        cutoff="2026-03-01",
        evidence=[
            dict(
                id="e",
                source_id="s",
                document_id="d",
                geography="Pakistan",
                published_at="2026-01-01",
                background=False,
                body_words=55,
                text="A sample product costs Rs80 per 3kg bag in the wholesale market, while the same bag is being sold at Rs90 at retail outlets.",
            )
        ],
    )
    ctx = resolve(row)
    ref = ctx.checks[0]["ref"]
    data.update(
        sales_unit="3kg bag", overrides={}, input_refs=dict(price=ref, unit_cost=ref)
    )
    p = prepare(Request(**data), ctx)
    assert (
        p.status == "needs_inputs"
        and p.drivers["unit_cost"].mode == 80
        and p.drivers["price"].mode == 90
    )
    data["sales_unit"] = "1kg bag"
    assert not prepare(Request(**data), ctx).drivers


def test_end_to_end_without_generated_numbers(row, data):
    """Only scenario values feed the numeric result, even with an empty claim list."""
    import json

    from Aspire_Agents.adapter import packets
    from Aspire_Agents.runner import validate
    from Aspire_Debate.adapter import adapt
    from Aspire_Debate.configuration import WEIGHTS
    from Aspire_Debate.fusion import fuse

    row["scenario"]["assumptions"] = [
        dict(
            id=str(i),
            label=label,
            custom=True,
            value=n,
            unit=unit,
            period="month",
            currency="PKR" if unit.startswith("money") else None,
        )
        for i, (label, n, unit) in enumerate(
            [
                ("Monthly Leads", 500, "leads"),
                ("Conversion Rate", 10, "%"),
                ("Units per Order", 2, "units/order"),
                ("Selling Price", 60, "money/unit"),
                ("Cost per Unit", 40, "money/unit"),
                ("Monthly Advertising Spend", 1000, "money"),
                ("Target Marketing ROI", 30, "%"),
            ]
        )
    ]
    output = dict(
        scenario=row["scenario"],
        quality={"limited_evidence": True},
        agent_contexts={r: dict(evidence_refs=[]) for r in WEIGHTS},
        evidence=[],
    )
    roles = {}
    for role, p in packets(output).items():
        raw = json.dumps(
            dict(
                recommendation="Test the campaign first.",
                alternative="Wait.",
                claims=[],
                assumptions=[],
                constraint_checks={},
                missing_inputs=["Verify costs"],
                confidence=0.5,
            )
        )
        roles[role] = {**validate(raw, p, {}).model_dump(), "packet": p.model_dump()}
    inputs = adapt(output, roles)
    row["debate"] = fuse(
        dict(inputs=inputs, policy=dict(weights=WEIGHTS)),
        dict(
            positions=inputs["positions"],
            number=1,
            stop="consensus",
            check=dict(conflicts=[], detection_error=None),
        ),
    )
    data.update(model="marketing_roi", target=None, overrides={})
    result = run(prepare(Request(**data), resolve(row)))
    assert result.prepared.sources["orders"] == "M6:derived:orders"
    assert result.outcome.overall.median == 100 and result.prepared.context.warnings
