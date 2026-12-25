import pytest

from Aspire_Simulation.models import calculate


@pytest.mark.parametrize("volume,expected", [(0, -150), (25, 0), (30, 30)])
def test_sales(volume, expected):
    assert (
        calculate(
            "sales_profit", dict(price=10, unit_cost=4, volume=volume, fixed_cost=150)
        )
        == expected
    )


def test_savings():
    assert (
        calculate(
            "adoption_savings",
            dict(hours_saved=12, hourly_value=500, monthly_cost=2000),
        )
        == 4000
    )
    with pytest.raises(ValueError):
        calculate("unsupported", {})
