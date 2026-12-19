from typing import Literal
from uuid import UUID

from pydantic import Field

from Aspire_Agents.contracts import Role
from Aspire_Global_RAG.scenario import Contract

Stance = Literal["proceed", "pilot", "investigate", "defer", "reject"]


class Start(Contract):
    agent_run_id: UUID
    retry_missing: bool = True
    round_cap: int | None = Field(default=None, ge=1, le=3, strict=True)


class Position(Contract):
    role: Role
    stance: Stance
    reason: str = Field(min_length=1, max_length=1600)
    metric: str | None = None
    trigger: str | None = None
    objection: str
    refs: list[str]
    constraints: dict[str, str]
    gaps: list[str]
    cap: float = Field(ge=0, le=1)
    limited: bool
    source: Literal["review", "legacy", "revision", "carried", "unchanged"]
    addressed: list[str] = Field(default_factory=list)
    error: str | None = None


class Conflict(Contract):
    left: Role
    right: Role
    issue: str = Field(min_length=3, max_length=500)
    kind: Literal["stance", "constraint", "reasoning"]
    refs: list[str]
    left_statement: str
    right_statement: str


class Revision(Contract):
    stance: Stance
    reason: str = Field(min_length=10, max_length=950)
    objection: str = Field(min_length=3, max_length=500)
    refs: list[str] = Field(max_length=8)
    addressed: list[str] = Field(min_length=1)
