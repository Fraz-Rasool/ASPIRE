from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from Aspire_Global_RAG.scenario import Contract, Scenario
from Aspire_Common.quantities import Quantity

Role = Literal["ceo", "finance", "marketing", "product"]


class Start(Contract):
    rag_run_id: UUID
    use_playbooks: bool = True


class Packet(Contract):
    numeric_candidates: list[Quantity] = Field(default_factory=list)
    role: Role
    scenario: Scenario
    domain: str
    geography: str
    evidence: list[dict]
    context: list[dict]
    observations: list[dict]
    needs: list[dict]
    focus_rows: list[str]
    limitations: list[str]
    limited: bool
    cap: float = Field(ge=0, le=1)
    methods: list[dict] = Field(default_factory=list)
    benchmarks: list[dict] = Field(default_factory=list)
    calculations: list[dict] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)


class Claim(Contract):
    text: str = Field(min_length=1, max_length=900)
    refs: list[str] = Field(min_length=1, max_length=5)


class Review(Contract):
    stance: Literal["proceed", "pilot", "defer", "reject", "investigate"]
    metric: str = Field(min_length=3, max_length=400)
    trigger: str = Field(min_length=3, max_length=500)
    objection: str = Field(min_length=3, max_length=500)


class Decision(Contract):
    review: Review | None = None
    recommendation: str = Field(min_length=1, max_length=1400)
    alternative: str = Field(min_length=1, max_length=900)
    claims: list[Claim] = Field(max_length=5)
    assumptions: list[str]
    constraint_checks: dict[str, str]
    missing_inputs: list[str]
    confidence: float = Field(ge=0, le=1)
    method_ids: list[str] = Field(default_factory=list)


class Result(Contract):
    quantities: list[Quantity] = Field(default_factory=list)
    version: Literal["1.0"] = "1.0"
    role: Role
    status: Literal["complete", "limited", "failed"]
    decision: Decision | None = None
    error: str | None = None

    @model_validator(mode="after")
    def coherent(self):
        if (self.status == "failed") != (self.decision is None) or bool(self.error) != (
            self.status == "failed"
        ):
            raise ValueError("Inconsistent decision status")
        return self
