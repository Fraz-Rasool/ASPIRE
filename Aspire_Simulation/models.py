"""All inputs refer to the same month and currency. Works on scalars and vectors."""

import numpy as np

from Aspire_Common.quantities import FIELDS

PERCENT = {"investment_return", "marketing_roi"}
DRIVERS = {
    "sales_profit": "volume price unit_cost fixed_cost",
    "adoption_savings": "hours_saved hourly_value monthly_cost",
    "market_entry": "demand capacity price unit_cost fixed_cost entry_cost",
    "pricing_change": "volume price volume_before price_before unit_cost",
    "marketing_roi": "orders price unit_cost ad_spend",
    "investment_return": "monthly_inflow monthly_expenses investment",
    "inventory": "stock demand price unit_cost holding_cost fixed_cost",
    "prevention_savings": "likelihood residual event_loss prevention_cost",
}
SPECS = {
    model: {k: FIELDS[k][:2] for k in fields.split()}
    for model, fields in DRIVERS.items()
}
NOTES = {
    "sales_profit": "Sales contribution less fixed overhead. Sales volume must be feasible.",
    "adoption_savings": "Value of time saved less monthly cost. Time value may differ from cash savings.",
    "market_entry": "Sales capped at production capacity. Entry cost is the monthly allocation excluding regular overhead.",
    "pricing_change": "Change in contribution at the proposed price and volume. Unit cost and overhead stay unchanged.",
    "marketing_roi": "Incremental unit contribution less ad spend, divided by ad spend. Attributed orders must be in units.",
    "investment_return": "Monthly net operating benefit as a percentage of initial investment. Excludes resale and principal recovery.",
    "inventory": "Cash after procurement and holding costs. Unsold stock has no resale credit in this month.",
    "prevention_savings": "Reduction in expected monthly loss less prevention cost. One incident at most. No compliance determination.",
}


def calculate(model, x):
    if model == "sales_profit":
        return x["volume"] * (x["price"] - x["unit_cost"]) - x["fixed_cost"]
    if model == "adoption_savings":
        return x["hours_saved"] * x["hourly_value"] - x["monthly_cost"]
    if model == "market_entry":
        return (
            np.minimum(x["demand"], x["capacity"]) * (x["price"] - x["unit_cost"])
            - x["fixed_cost"]
            - x["entry_cost"]
        )
    if model == "pricing_change":
        return x["volume"] * (x["price"] - x["unit_cost"]) - x["volume_before"] * (
            x["price_before"] - x["unit_cost"]
        )
    if model == "marketing_roi":
        return (
            100
            * (x["orders"] * (x["price"] - x["unit_cost"]) - x["ad_spend"])
            / x["ad_spend"]
        )
    if model == "investment_return":
        return 100 * (x["monthly_inflow"] - x["monthly_expenses"]) / x["investment"]
    if model == "inventory":
        sold = np.minimum(x["stock"], x["demand"])
        return (
            sold * x["price"]
            - x["stock"] * x["unit_cost"]
            - (x["stock"] - sold) * x["holding_cost"]
            - x["fixed_cost"]
        )
    if model == "prevention_savings":
        return (x["likelihood"] - x["residual"]) * x["event_loss"] / 100 - x[
            "prevention_cost"
        ]
    raise ValueError("Unsupported model")
