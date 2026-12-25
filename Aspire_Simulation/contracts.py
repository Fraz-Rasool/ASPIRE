"""Versioned M9 wire types. Only monthly models are supported in v1."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from Aspire_Common.quantities import Quantity

Text = Annotated[str, Field(min_length=1, max_length=300)]
Amount = Annotated[float, Field(strict=True, ge=0, le=1e12)]
Probability = Annotated[float, Field(strict=True, ge=0, le=1)]
Currency = Annotated[str, Field(pattern="^[A-Z]{3}$")]
Driver = Literal[
    "price",
    "volume",
    "unit_cost",
    "fixed_cost",
    "hours_saved",
    "hourly_value",
    "monthly_cost",
    "demand",
    "capacity",
    "entry_cost",
    "price_before",
    "volume_before",
    "orders",
    "ad_spend",
    "investment",
    "monthly_inflow",
    "monthly_expenses",
    "stock",
    "holding_cost",
    "likelihood",
    "residual",
    "event_loss",
    "prevention_cost",
]
Unit = Literal["money/unit", "units", "money", "hours", "money/hour", "%"]
CaseName = Literal["pessimistic", "expected", "optimistic"]


class Contract(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )


class Value(Contract):
    mode: Amount
    low: Amount | None = None
    high: Amount | None = None
    unit: Unit
    currency: Currency | None = None
    period: Literal["month"]
    source: Text
    illustrative: bool = False

    @model_validator(mode="after")
    def ordered(self):
        if self.low is None and self.high is None:
            return self
        if (
            self.low is None
            or self.high is None
            or not self.low <= self.mode <= self.high
        ):
            raise ValueError(
                "Supply low <= mode <= high or mode alone for a fixed value"
            )
        return self


class Risk(Contract):
    id: Text
    source: Text
    likelihood: Probability
    loss: Amount
    currency: Currency
    period: Literal["month"]
    already_included: bool = False
    fixture: bool = True


class Request(Contract):
    schema_version: Literal["1.0"] = "1.0"
    debate_run_id: UUID
    option: Text | None = None
    model: Text | None = None
    sales_unit: Text | None = None
    currency: Currency | None = None
    period: Literal["month"] = "month"
    target: Value | None = None
    overrides: dict[Driver, Value] = Field(default_factory=dict)
    input_refs: dict[Driver, Text] = Field(default_factory=dict)
    benchmark_id: Text | None = None
    risks: list[Risk] = Field(default_factory=list, max_length=32)
    seed: int = Field(default=42, strict=True, ge=0, le=2**32 - 1)
    trials: int = Field(default=1000, strict=True, ge=1, le=100000)

    @model_validator(mode="after")
    def unique_risks(self):
        if len({r.id for r in self.risks}) != len(self.risks):
            raise ValueError("Duplicate risk ID")
        return self


class Context(Contract):
    candidates: list[Quantity] = Field(default_factory=list)
    benchmarks: list[dict] = Field(default_factory=list)
    checks: list[dict] = Field(default_factory=list)
    cutoff: str = ""
    geography: str = ""
    agent_run_id: UUID
    rag_run_id: UUID
    scenario: dict
    debate: dict
    finance_source: Literal["M6", "M7", "missing"]
    calculations: list[dict]
    observations: list[dict]
    warnings: list[str]


class Prepared(Contract):
    diagnostics: list[dict] = Field(default_factory=list)
    resolved_target: Value | None = None
    sources: dict[str, str] = Field(default_factory=dict)
    conditional: list[str] = Field(default_factory=list)
    request: Request
    context: Context
    status: Literal["ready", "needs_inputs", "unsupported"]
    missing: list[str]
    drivers: dict[Driver, Value]
    illustrative: bool


class Projection(Contract):
    minimum: float
    median: float
    maximum: float

    @model_validator(mode="after")
    def ordered(self):
        if not self.minimum <= self.median <= self.maximum:
            raise ValueError("Projection must be ordered")
        return self


class Case(Contract):
    name: CaseName
    lower_inclusive: float | None
    upper_exclusive: float | None
    count: int = Field(ge=0)
    probability: Probability
    projection: Projection | None


class Outcome(Contract):
    kpi: Literal[
        "sales_profit",
        "adoption_savings",
        "market_entry",
        "pricing_change",
        "marketing_roi",
        "investment_return",
        "inventory",
        "prevention_savings",
    ]
    unit: Literal["money", "%"] = "money"
    trials: int
    cases: list[Case] = Field(min_length=3, max_length=3)
    overall: Projection
    sensitivity: list[dict]
    risk_effects: list[dict]
    constraints: list[dict]
    assumptions: list[str]

    @model_validator(mode="after")
    def partition(self):
        if (
            [c.name for c in self.cases] != ["pessimistic", "expected", "optimistic"]
            or self.trials <= 0
            or sum(c.count for c in self.cases) != self.trials
        ):
            raise ValueError("Cases must partition all trials")
        loss, middle, gain = self.cases
        if (
            loss.lower_inclusive is not None
            or loss.upper_exclusive != 0
            or middle.lower_inclusive != 0
            or middle.upper_exclusive is None
            or middle.upper_exclusive <= 0
            or gain.lower_inclusive != middle.upper_exclusive
            or gain.upper_exclusive is not None
        ):
            raise ValueError("Non-contiguous case boundaries")
        for c in self.cases:
            if c.projection and (
                (
                    c.lower_inclusive is not None
                    and c.projection.minimum < c.lower_inclusive
                )
                or (
                    c.upper_exclusive is not None
                    and c.projection.maximum >= c.upper_exclusive
                )
            ):
                raise ValueError("Projection outside case boundaries")
            if c.probability != c.count / self.trials or (c.projection is None) != (
                c.count == 0
            ):
                raise ValueError("Invalid probability or projection")
        return self


class Result(Contract):
    engine_version: Literal["m9-1.0", "m9-1.1"] = "m9-1.1"
    simulation_run_id: UUID
    status: Literal["complete", "needs_inputs", "unsupported"]
    prepared: Prepared
    outcome: Outcome | None = None

    @model_validator(mode="after")
    def consistent(self):
        expected = (
            "complete" if self.prepared.status == "ready" else self.prepared.status
        )
        if self.status != expected or (self.status == "complete") != (
            self.outcome is not None
        ):
            raise ValueError("Result does not match input readiness")
        req = self.prepared.request
        target = self.prepared.resolved_target or req.target
        if self.outcome and (
            self.outcome.kpi != req.model
            or self.outcome.trials != req.trials
            or not target
            or self.outcome.cases[2].lower_inclusive != target.mode
        ):
            raise ValueError("Outcome does not match request")
        return self
