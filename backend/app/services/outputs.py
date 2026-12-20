"""Version 1 application-side result DTOs. No model inference or score generation."""

from datetime import date
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Role = Literal["ceo", "finance", "marketing", "product"]
Kind = Literal["Financial", "Market", "Product", "Competitive"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=15000)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Id = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,99}$")]
Fraction = Annotated[float, Field(ge=0, le=1)]
Score = Annotated[float, Field(ge=0, le=100)]
Stance = Annotated[float, Field(ge=-1, le=1)]
Round = Annotated[int, Field(ge=1, le=3)]
Count = Annotated[int, Field(ge=0, le=2**53 - 1)]
Points = Annotated[list[Text], Field(max_length=12)]
Roles = Annotated[list[Role], Field(max_length=4)]


def unique(items):
    values = list(items)
    if len(set(values)) != len(values):
        raise ValueError("Duplicate entries")


def total(values):
    if abs(sum(values) - 1) > 1e-6:
        raise ValueError("Invalid total")


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True, allow_inf_nan=False)


class Cited(Model):
    sources: list[Id] = Field(default_factory=list, max_length=20)


class Finding(Cited):
    summary: Text


class Recommendation(Finding):
    decision: Text
    conditions: Points = []
    nextSteps: Points = []


class Component(Model):
    score: Fraction
    weight: Fraction | None = None
    contribution: Fraction | None = None


class Confidence(Finding):
    score: Fraction
    components: dict[Literal["agreement", "evidence", "recommendation"], Component]


class Trend(Finding):
    label: Literal["Growing", "Stable", "Declining", "Uncertain"]
    score: Fraction


class Risk(Finding):
    level: Literal["Low", "Medium", "High"]
    score: Score
    drivers: Points = []
    mitigations: Points = []

    @model_validator(mode="after")
    def consistent(self):
        expected = "Low" if self.score <= 33 else "Medium" if self.score <= 66 else "High"
        if self.level != expected or expected == "High" and not self.mitigations:
            raise ValueError("Inconsistent risk or absent mitigation")
        return self


class Overall(Risk):
    breakdown: dict[Kind, Risk] = Field(min_length=4)
    weighting: dict[Literal["rules", "model"], Fraction] | None = Field(None, min_length=2)


class Outcome(Finding):
    name: Title
    kind: Literal["Pessimistic", "Expected", "Optimistic", "Additional"]
    probability: Fraction
    value: float


class Simulation(Model):
    metric: Title
    horizon: Title
    unit: Title
    currency: str | None = Field(None, pattern="^[A-Z]{3}$")
    cases: list[Outcome] = Field(min_length=3, max_length=12)


class Agent(Finding):
    role: Role
    initial: Text | None = None
    concern: Text | None = None


class Consensus(Finding):
    participants: Roles = Field(min_length=1)
    rounds: int = Field(ge=0, le=3)
    agreement: Fraction | None = None
    disagreements: Points = []
    weights: dict[Role, Fraction] | None = Field(None, min_length=4)


class Source(Model):
    id: Id
    title: Title
    url: str | None = Field(None, max_length=2048)
    publicationDate: str | None = None
    collectedDate: str | None = None
    relevance: Fraction | None = None
    excerpt: Text | None = None

    @field_validator("url")
    @classmethod
    def safe_link(cls, value):
        if value is not None:
            parsed = urlsplit(value)
            if (
                not value.startswith("https://")
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or "\\" in value
                or any(c.isspace() for c in value)
            ):
                raise ValueError("Invalid evidence link")
            _ = parsed.port
        return value


class Evidence(Model):
    limited: bool
    chunks: Count
    uniqueSources: Count | None = None
    citedClaims: Count | None = None
    sources: list[Source] = Field(max_length=50)


class Step(Finding):
    topic: Literal[
        "Scenario",
        "Evidence",
        "Agent perspectives",
        "Consensus",
        "Market trend",
        "Business risk",
        "Simulation",
        "Confidence",
        "Recommendation",
    ]


class Explanation(Model):
    summary: Text
    steps: list[Step] = Field(min_length=1, max_length=20)


class Note(Cited):
    summary: Short


class Revision(Note):
    round: Round
    stance: Stance | None = None


class History(Model):
    role: Role
    initialStance: Stance | None = None
    finalStance: Stance | None = None
    revisions: list[Revision] = Field(max_length=3)


class Debate(Note):
    round: Round
    agents: Roles


class Position(Note):
    role: Role


class Contradiction(Note):
    id: Id
    topic: Short
    round: Round
    resolved: bool
    resolution: Short | None = None
    positions: list[Position] = Field(min_length=2, max_length=4)


class Perspectives(Model):
    history: list[History] = Field(max_length=4)
    rounds: list[Debate] = Field(max_length=3)
    contradictions: list[Contradiction] = Field(max_length=18)
    fusedStance: Stance | None = None


class Chunk(Model):
    id: Id
    sourceId: Id
    excerpt: Short
    relevance: Fraction | None = None
    agents: Roles = []
    claims: list[Short] = Field(default_factory=list, max_length=12)
    kind: Short | None = Field(None, max_length=80)


class Observation(Cited):
    date: str
    observed: float | None
    forecast: float | None = None


class Indicator(Model):
    name: Short
    value: float
    unit: Short


class Series(Model):
    metric: Short
    unit: Short
    observations: list[Observation] = Field(min_length=2, max_length=500)
    indicators: list[Indicator] = Field(default_factory=list, max_length=20)
    limitation: Short | None = None


class Bin(Model):
    lower: float
    upper: float
    count: Count


class Histogram(Model):
    kind: Literal["bins"]
    bins: list[Bin] = Field(min_length=1, max_length=200)


class Samples(Model):
    kind: Literal["samples"]
    samples: list[float] = Field(min_length=2, max_length=5000)


class Statistics(Model):
    minimum: float
    maximum: float
    mean: float | None = None
    median: float | None = None


class Assumption(Model):
    name: Short
    value: Short
    origin: Literal["Scenario", "Model default"]


class Distribution(Model):
    distribution: Histogram | Samples | None = None
    statistics: Statistics | None = None
    assumptions: list[Assumption] = Field(default_factory=list, max_length=30)
    method: Short | None = None


class Constraint(Note):
    name: Short


class RiskDetails(Model):
    method: Short | None = None
    rulesScore: Score | None = None
    modelScore: Score | None = None
    constraints: list[Constraint] = Field(default_factory=list, max_length=20)


class ConfidenceDetails(Model):
    method: Short | None = None
    uncapped: Fraction | None = None


class Analytics(Model):
    agents: Perspectives | None = None
    evidence: list[Chunk] = Field(default_factory=list, max_length=150)
    trend: Series | None = None
    risk: RiskDetails | None = None
    confidence: ConfidenceDetails | None = None
    simulation: Distribution | None = None


class Output(Model):
    status: Literal["completed"]
    recommendation: Recommendation
    confidence: Confidence
    trend: Trend
    risk: Overall
    simulation: Simulation
    agents: list[Agent] = Field(min_length=4, max_length=4)
    consensus: Consensus
    evidence: Evidence
    reasoning: Explanation
    analytics: Analytics | None = None

    @model_validator(mode="after")
    def consistency(self):
        evidence = self.evidence
        ids = [item.id for item in evidence.sources]
        unique(ids)
        count = evidence.uniqueSources if evidence.uniqueSources is not None else len(ids)
        if (
            not len(ids) <= count <= evidence.chunks
            or evidence.limited != (evidence.chunks < 3)
            or evidence.limited
            and self.confidence.score > 0.6
        ):
            raise ValueError("Evidence mismatch")
        for source in evidence.sources:
            for day in (source.publicationDate, source.collectedDate):
                if day is not None and date.fromisoformat(day).isoformat() != day:
                    raise ValueError("Invalid date")
        unique(agent.role for agent in self.agents)
        unique(self.consensus.participants)
        for weights in (self.consensus.weights, self.risk.weighting):
            if weights:
                total(weights.values())
        components = self.confidence.components.values()
        if len(components) != 3:
            raise ValueError("Missing confidence components")
        if all(c.weight is not None for c in components):
            total(c.weight for c in components)
        cases = self.simulation.cases
        unique(c.name.casefold() for c in cases)
        total(c.probability for c in cases)
        if sorted(c.kind for c in cases if c.kind != "Additional") != [
            "Expected",
            "Optimistic",
            "Pessimistic",
        ]:
            raise ValueError("Missing outcome")
        findings = [
            self.recommendation,
            self.confidence,
            self.trend,
            self.risk,
            *self.risk.breakdown.values(),
            *cases,
            *self.agents,
            self.consensus,
            *self.reasoning.steps,
        ]
        a = self.analytics or Analytics()
        if a.agents:
            unique(item.role for item in a.agents.history)
            unique(item.id for item in a.agents.contradictions)
            unique(item.round for item in a.agents.rounds)
            for item in a.agents.history:
                unique(r.round for r in item.revisions)
                findings.extend(item.revisions)
            for r in a.agents.rounds:
                unique(r.agents)
                findings.append(r)
            for item in a.agents.contradictions:
                unique(p.role for p in item.positions)
                findings.extend([item, *item.positions])
        unique(item.id for item in a.evidence)
        if len(a.evidence) > evidence.chunks or any(item.sourceId not in ids for item in a.evidence):
            raise ValueError("Invalid evidence details")
        for item in a.evidence:
            unique(item.agents)
        if a.trend:
            points = a.trend.observations
            unique(item.date for item in points)
            if any(date.fromisoformat(item.date).isoformat() != item.date for item in points) or all(
                item.observed is None and item.forecast is None for item in points
            ):
                raise ValueError("Invalid observations")
            findings.extend(points)
        if a.risk:
            findings.extend(a.risk.constraints)
        if any(
            set(item.sources).difference(ids) or getattr(item, "round", 0) > self.consensus.rounds
            for item in findings
        ):
            raise ValueError("Invalid citation or round")
        if (
            a.confidence
            and a.confidence.uncapped is not None
            and abs(min(a.confidence.uncapped, 0.6 if evidence.limited else 1) - self.confidence.score) > 1e-6
        ):
            raise ValueError("Inconsistent confidence")
        if a.simulation:
            stats = a.simulation.statistics
            if stats and (
                stats.minimum > stats.maximum
                or any(
                    value is not None and not stats.minimum <= value <= stats.maximum
                    for value in (stats.mean, stats.median)
                )
            ):
                raise ValueError("Invalid statistics")
            if isinstance(a.simulation.distribution, Histogram):
                bins = a.simulation.distribution.bins
                if not 0 < sum(b.count for b in bins) < 2**53 or any(
                    b.lower >= b.upper or i and b.lower < bins[i - 1].upper for i, b in enumerate(bins)
                ):
                    raise ValueError("Invalid bins")
        return self

    def content(self):
        data = self.model_dump(exclude_none=True, exclude_unset=True)
        # Explicit null observations denote gaps, including forecast-only dates.
        if self.analytics and self.analytics.trend:
            for point in data["analytics"]["trend"]["observations"]:
                point.setdefault("observed", None)
        return data
