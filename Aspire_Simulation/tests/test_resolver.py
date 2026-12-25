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
