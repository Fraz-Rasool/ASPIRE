"""Small, auditable numeric handoff shared by M4, M6 and M7."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Quantity(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )
    id: str = Field(min_length=1)
    metric: str = Field(min_length=1)
    value: float = Field(ge=0, le=1e12, strict=True)
    unit: str = Field(min_length=1)
    currency: str | None = None
    period: str
    geography: str
    source: str = Field(min_length=1)
    refs: list[str] = Field(min_length=1)
    kind: Literal[
        "assumption", "constraint", "observation", "quote", "calculation", "benchmark"
    ]
    date: str = ""
    subject: str = ""
    note: str = ""
    role: str = ""


# Keep business targets, limits and observations distinct even if both are money.
FIELDS = {
    "price": ("Selling Price", "money/unit", "finance marketing"),
    "unit_cost": ("Cost per Unit", "money/unit", "finance product"),
    "volume": ("Expected Sales Volume", "units", "marketing"),
    "demand": ("Expected Customer Demand", "units", "marketing"),
    "capacity": ("Production Capacity", "units", "product"),
    "fixed_cost": ("Monthly Operating Costs", "money", "finance"),
    "hours_saved": ("Hours Saved", "hours", "product"),
    "tasks": ("Monthly Tasks", "tasks", "product"),
    "minutes_saved": ("Minutes Saved per Task", "minutes/task", "product"),
    "roi_target": ("Target Marketing ROI", "%", "ceo"),
    "return_target": ("Target Investment Return", "%", "ceo"),
    "monthly_inflow": ("Monthly Investment Inflow", "money", "finance"),
    "monthly_expenses": ("Monthly Investment Expenses", "money", "finance"),
    "entry_cost": ("Monthly Entry Cost", "money", "finance"),
    "price_before": ("Current Selling Price", "money/unit", "finance marketing"),
    "volume_before": ("Current Sales Volume", "units", "marketing"),
    "units_per_order": ("Units per Order", "units/order", "marketing"),
    "hourly_value": ("Hourly Value", "money/hour", "finance"),
    "monthly_cost": ("Monthly Adoption Cost", "money", "finance product"),
    "target": ("Monthly Profit Target", "money", "ceo"),
    "increment_target": ("Monthly Contribution Increase Target", "money", "ceo"),
    "cash_target": ("Monthly Cash Target", "money", "ceo"),
    "savings_target": ("Monthly Savings Target", "money", "ceo"),
    "investment": ("Initial Investment", "money", "finance ceo"),
    "duration": ("Project Duration", "months", "ceo"),
    "budget": ("Maximum Investment Budget", "money", "ceo"),
    "conversion": ("Conversion Rate", "%", "marketing"),
    "leads": ("Monthly Leads", "leads", "marketing"),
    "ad_spend": ("Monthly Advertising Spend", "money", "marketing"),
    "orders": ("Attributed Orders", "units", "marketing"),
    "stock": ("Inventory Available", "units", "product"),
    "holding_cost": ("Holding Cost per Unit", "money/unit", "product finance"),
    "event_loss": ("Loss per Incident", "money", "finance"),
    "likelihood": ("Monthly Incident Probability", "%", "product"),
    "residual": ("Residual Incident Probability", "%", "product"),
    "prevention_cost": ("Monthly Prevention Cost", "money", "finance product"),
    "gross_margin": ("Gross margin", "%", "finance"),
}
