"""All inputs refer to the same month and currency. Works on scalars and vectors."""


def calculate(model, x):
    if model == "sales_profit":
        return x["volume"] * (x["price"] - x["unit_cost"]) - x["fixed_cost"]
    if model == "adoption_savings":
        return x["hours_saved"] * x["hourly_value"] - x["monthly_cost"]
    raise ValueError("Unsupported model")
