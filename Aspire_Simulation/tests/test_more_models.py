import pytest

from Aspire_Simulation.adapter import prepare, resolve
from Aspire_Simulation.contracts import Request
from Aspire_Simulation.models import PERCENT, SPECS
from Aspire_Simulation.service import run

from .conftest import value


@pytest.mark.parametrize(
    "model,values,expected",
    [
        ("market_entry", [100, 70, 20, 12, 200, 60], 300),
        ("pricing_change", [90, 20, 100, 18, 12], 120),
        ("marketing_roi", [50, 20, 12, 250], 60),
        ("investment_return", [1200, 1400, 5000], -4),
        ("inventory", [100, 70, 20, 12, 2, 100], 40),
        ("prevention_savings", [30, 10, 4000, 300], 500),
    ],
)
def test_new_models(row, data, model, values, expected):
    data.update(
        model=model,
        target=value(10, "%" if model in PERCENT else "money"),
        overrides={
            key: value(n, unit)
            for (key, (_, unit)), n in zip(SPECS[model].items(), values, strict=True)
        },
    )
    out = run(prepare(Request(**data), resolve(row))).outcome
    assert out.overall.median == expected and out.trials == 1000
    assert out.unit == data["target"]["unit"]
    key = next(iter(data["overrides"]))
    data["overrides"][key]["low"] = values[0] * 0.5
    data["overrides"][key]["high"] = values[0] * 1.2
    random = run(prepare(Request(**data), resolve(row))).outcome
    assert sum(c.count for c in random.cases) == 1000
    if model in PERCENT:
        denom = "investment" if model == "investment_return" else "ad_spend"
        data["overrides"][denom]["mode"] = 0
        assert prepare(Request(**data), resolve(row)).status == "needs_inputs"


def test_percent_risk(row, data):
    data.update(
        model="investment_return",
        overrides=dict(
            monthly_inflow=value(500),
            monthly_expenses=value(100),
            investment=value(2000),
        ),
        target=value(18, "%"),
        risks=[
            dict(
                id="r",
                source="test",
                loss=100,
                likelihood=1,
                currency="PKR",
                period="month",
            )
        ],
    )
    result = run(prepare(Request(**data), resolve(row)))
    assert result.outcome.overall.median == 15 and result.outcome.cases[1].count == 1000
