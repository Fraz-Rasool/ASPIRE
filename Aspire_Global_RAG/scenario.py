"""Versioned contract shared by the API, examples and review runner."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

GENERAL = ["Budget", "Market", "Timeline", "Operations"]
ASSUMPTIONS = {
    "Market and customers": [
        "Expected Customer Demand",
        "Market Growth Rate",
        "Customer Acquisition Cost",
        "Conversion Rate",
        "Customer Retention Rate",
        "Product Adoption Rate",
        "Seasonal Demand",
    ],
    "Financial": [
        "Selling Price",
        "Cost per Unit",
        "Monthly Operating Costs",
        "Expected Sales Volume",
        "Expected Revenue",
        "Expected Profit Margin",
        "Inflation Rate",
    ],
    "Operations": [
        "Supplier Reliability",
        "Competitive Intensity",
        "Marketing Effectiveness",
        "Production Capacity",
    ],
    "General": GENERAL,
}
CONSTRAINTS = {
    "Financial": [
        "Maximum Investment Budget",
        "Marketing Budget Limit",
        "Maximum Operating Expenses",
        "Minimum Acceptable Profit Margin",
        "Maximum Acceptable Loss",
        "Maximum Acceptable Risk",
    ],
    "Time": ["Launch Deadline", "Project Duration", "Break-even Deadline"],
    "Market and geography": [
        "Geographic Restriction",
        "Target Customer Segment",
        "Distribution Limitations",
    ],
    "Operations": [
        "Maximum Team Size",
        "Production Capacity Limit",
        "Supplier Limitations",
        "Inventory or Storage Capacity",
        "Technology Limitations",
        "Regulatory Requirements",
    ],
    "General": GENERAL,
}
ROLES = ("ceo", "finance", "marketing", "product")


class Contract(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class Row(Contract):
    id: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=160)
    custom: bool = False
    value: str | int | float
    unit: str | None = None
    currency: str | None = None
    period: str | None = None

    @model_validator(mode="after")
    def populated(self):
        if isinstance(self.value, str) and not 1 <= len(self.value) <= 1000:
            raise ValueError("Provide a value up to 1000 characters")
        return self


class Scenario(Contract):
    schema_version: Literal["1.0"] = "1.0"
    scenario_id: str = Field(min_length=1, max_length=128)
    status: Literal["saved"] = "saved"
    title: str = Field(min_length=1)
    description: str = Field(min_length=50, max_length=2000)
    assumptions: list[Row] = Field(default_factory=list)
    constraints: list[Row] = Field(default_factory=list)
    domain: str = ""
    subdomain: str = ""
    geography: str = ""

    @model_validator(mode="after")
    def validate_rows(self):
        seen = set()
        for rows, choices in [
            (self.assumptions, ASSUMPTIONS),
            (self.constraints, CONSTRAINTS),
        ]:
            for row in rows:
                if row.id in seen:
                    raise ValueError("Each row needs a unique id")
                seen.add(row.id)
                if not row.custom and not any(
                    row.label in group for group in choices.values()
                ):
                    raise ValueError(
                        "Unknown preset. Use custom=true for your own label"
                    )
        return self
