import numpy as np

from Aspire_Simulation.adapter import prepare, resolve
from Aspire_Simulation.contracts import Request
from Aspire_Simulation.engine import sample


def inputs(row, data):
    return prepare(Request(**data), resolve(row))


def test_draws(row, data):
    data["overrides"]["volume"].update(low=0, high=100)
    data["overrides"]["price"].update(low=10, high=10)
    draws, _ = sample(inputs(row, data))
    v = draws["volume"]
    assert len(v) == 1000 and 0 <= v.min() < v.max() <= 100
    assert np.all(draws["price"] == 10)
    assert np.array_equal(v, sample(inputs(row, data))[0]["volume"])
    data["seed"] = 44
    assert not np.array_equal(v, sample(inputs(row, data))[0]["volume"])


def test_risks_and_limits(row, data):
    from Aspire_Simulation.engine import apply_risks, check_constraints

    risk = dict(
        id="shipping",
        source="test",
        likelihood=1,
        loss=100,
        currency="PKR",
        period="month",
    )
    data["risks"] = [risk, dict(risk, id="returns", already_included=True)]
    row["scenario"]["constraints"] = [
        dict(
            id="loss",
            label="Maximum Acceptable Loss",
            value=20,
            currency="PKR",
            period="month",
            unit="money",
        ),
        dict(id="geo", label="Geographic Restriction", value="Pakistan"),
    ]
    ready = inputs(row, data)
    draws, rng = sample(ready)
    adjusted, effects = apply_risks(ready.request, np.full(1000, 70.0), rng)
    assert np.all(adjusted == -30) and [e["hits"] for e in effects] == [0, 1000]
    checks = check_constraints(ready, draws, adjusted)
    assert checks[0]["probability"] == 1 and checks[1]["status"] == "unverified"
    risk["currency"] = "USD"
    assert inputs(row, data).status == "needs_inputs"


def test_boundaries():
    from Aspire_Simulation.outcomes import partition

    cases = partition(np.array([-1, 0, 40, 100, 150]), 100)
    assert [c.count for c in cases] == [1, 2, 2]
    assert cases[1].projection.median == 20


def test_simulation(row, data):
    from Aspire_Simulation.engine import simulate

    result = simulate(inputs(row, data))
    assert result.overall.median == 70
    assert result.cases[0].projection is None and result.cases[0].upper_exclusive == 0
    assert [c.probability for c in result.cases] == [0, 1, 0]
    data["overrides"]["volume"].update(low=0, high=80)
    data["overrides"]["unit_cost"].update(low=3, high=6)
    out = simulate(inputs(row, data))
    assert out == simulate(inputs(row, data))
    assert sum(c.count for c in out.cases) == 1000 and all(
        c.count > 0 for c in out.cases
    )
    assert abs(sum(c.probability for c in out.cases) - 1) < 1e-12
    assert (
        out.sensitivity[0]["driver"] == "volume" and out.sensitivity[0]["swing"] == 480
    )


def test_m6_sales_basis(row, data):
    from Aspire_Simulation.engine import simulate

    data.update(overrides={}, sales_unit="bottle")
    row["scenario"]["assumptions"] = [
        dict(id=str(i), label=label, value=n, unit=u, period="per month", currency=c)
        for i, (label, n, u, c) in enumerate(
            [
                ("Selling Price", 10, "bottle", "PKR"),
                ("Cost per Unit", 4, "bottle", "PKR"),
                ("Expected Sales Volume", 20, "bottle", None),
                ("Monthly Operating Costs", 50, "money", "PKR"),
            ]
        )
    ]
    row["scenario"]["constraints"] = [
        dict(
            id="capacity",
            label="Production Capacity Limit",
            unit="bottle",
            period="month",
            value=19,
        )
    ]
    out = simulate(inputs(row, data))
    assert out.overall.median == 70 and out.constraints[0]["violations"] == 1000
    row["scenario"]["assumptions"][1]["unit"] = "carton"
    assert inputs(row, data).status == "needs_inputs"


def test_savings_trial(row, data):
    from Aspire_Simulation.engine import simulate

    from .conftest import value

    data.update(
        model="adoption_savings",
        overrides=dict(
            hours_saved=value(10, "hours"),
            hourly_value=value(500, "money/hour"),
            monthly_cost=value(4900),
        ),
    )
    result = simulate(inputs(row, data))
    assert result.cases[2].count == 1000
    assert result.overall.median == 100


def test_corrupt_result(row, data):
    import pytest

    from Aspire_Simulation.contracts import Result
    from Aspire_Simulation.service import run

    raw = run(inputs(row, data)).model_dump()
    raw["outcome"]["cases"][1]["upper_exclusive"] = 50
    with pytest.raises(ValueError):
        Result.model_validate(raw)
