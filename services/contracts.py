"""Shared JSON records for the browser and verdict service."""

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    model_validator,
)


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Goal(StrEnum):
    STARTUP = "startup"
    PORTFOLIO = "portfolio"
    COURSE_PROJECT = "course_project"


class Dimension(StrEnum):
    DEMAND = "demand_pain"
    COMPETITION = "competition"
    DIFFERENTIATION = "differentiation"
    FEASIBILITY = "feasibility"
    RISK = "risk"
    LEARNING = "learning"


class Verdict(StrEnum):
    GO = "GO"
    PIVOT = "PIVOT"
    NO_GO = "NO-GO"
    INSUFFICIENT = "INSUFFICIENT_EVIDENCE"


Score = Annotated[float, Field(ge=0, le=5)]
Confidence = Annotated[float, Field(ge=0, le=1)]
Nonnegative = Annotated[float, Field(ge=0)]
Percent = Annotated[float, Field(ge=0, le=100)]
Text = Annotated[str, Field(min_length=1, max_length=4000)]


def now() -> datetime:
    return datetime.now(UTC)


def public_link(url: HttpUrl) -> HttpUrl:
    if url.username is not None or url.password is not None:
        raise ValueError("Source URLs must not contain credentials")
    return url


PublicURL = Annotated[HttpUrl, AfterValidator(public_link)]


class ProfileFields(Contract):
    skills: list[str] = Field(max_length=30)
    hours_per_week: Nonnegative = Field(le=168)
    weeks_available: int = Field(ge=1, le=104)
    team_size: int = Field(ge=1, le=30)
    compute: Literal["laptop", "free_gpu", "paid"]
    goal: Goal
    interests: list[str] = Field(max_length=30)

    @property
    def available_hours(self) -> float:
        return self.hours_per_week * self.weeks_available * self.team_size


class Profile(ProfileFields):
    user_id: str
    version: int = Field(default=1, ge=1)


class Evidence(Contract):
    evidence_id: Text
    card_id: Text
    quote: Text
    source: Text
    url: PublicURL
    retrieved_at: datetime = Field(default_factory=now)
    published_at: date | None = None
    niche_tags: list[str] = Field(default_factory=list, max_length=30)
    # A shared origin identifies syndicated or cross-posted copies.
    origin_id: Text | None = None


class IdeaCard(Contract):
    id: str | None = None
    name: Text
    summary: Text
    problem: str = Field(max_length=4000)
    customer: str = Field(max_length=4000)
    niche_tags: list[str] = Field(max_length=30)
    stage: str = "unknown"
    funding_usd: Nonnegative | None = None
    source: Literal["hackernews", "github", "producthunt"]
    url: PublicURL
    origin_url: PublicURL | None = None
    published_at: date | None
    fetched_at: date
    text: str = Field(max_length=40_000)


class DimensionScore(Contract):
    dimension: Dimension
    score: Score | None
    confidence: Confidence
    evidence_ids: list[str] = Field(max_length=30)
    features: dict[str, int | float | str | bool | None]
    reason: Text
    rubric_version: Text
    model: Text
    prompt_version: str | None = None

    @model_validator(mode="after")
    def require_support(self) -> Self:
        if self.score is not None and not self.evidence_ids:
            raise ValueError("Scored dimensions require evidence")
        if self.score is None and self.confidence != 0:
            raise ValueError("An abstention must have zero confidence")
        return self


class Thresholds(Contract):
    T_go: Percent
    T_no: Percent
    floor: Score

    @model_validator(mode="after")
    def check_order(self) -> Self:
        if self.T_no >= self.T_go:
            raise ValueError("T_no must be lower than T_go")
        return self


class Versions(Contract):
    engine: Text
    rubrics: Text
    profile_weights: Text


class Duplicate(Contract):
    name: Text
    evidence_id: Text


class VerdictInput(Contract):
    idea_id: Text
    version: int = Field(ge=1)
    run_id: Text
    profile: Profile
    evidence: list[Evidence] = Field(max_length=100)
    scores: list[DimensionScore] = Field(min_length=6, max_length=6)
    estimated_hours: Nonnegative | None
    legal_or_safety_blocker: str | None = None
    blocker_evidence_id: str | None = None
    duplicate: Duplicate | None = None

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        if {item.dimension for item in self.scores} != set(Dimension):
            raise ValueError("Exactly one score entry per dimension is required")
        retrieved = {item.evidence_id for item in self.evidence}
        if len(retrieved) != len(self.evidence):
            raise ValueError("Evidence IDs must be unique")
        cited = {ref for item in self.scores for ref in item.evidence_ids}
        if self.duplicate:
            cited.add(self.duplicate.evidence_id)
        if self.blocker_evidence_id:
            cited.add(self.blocker_evidence_id)
        if not cited <= retrieved:
            raise ValueError("Every cited evidence ID must have been retrieved")
        return self


class Objection(Contract):
    dimension: Dimension
    claim: Text
    evidence_ids: list[str] = Field(min_length=1, max_length=30)
    supported: bool


class Change(Contract):
    change: Text
    dimension: Dimension
    proposed_score: Score
    estimated_change_hours: Nonnegative
    revised_build_hours: Nonnegative | None = None


class VerdictRequest(Contract):
    case: VerdictInput
    objections: list[Objection] = Field(default_factory=list, max_length=30)


class WhatIfRequest(VerdictRequest):
    changes: list[Change] = Field(max_length=30)


class Proposal(Change):
    new_score: Percent
    new_verdict: Verdict
    stability: Literal["STABLE", "BORDERLINE"]


class Flip(Contract):
    dimension: Dimension
    adjustment: Literal["weight", "score"]
    direction: Literal["up", "down"]
    verdict: Verdict
    score: Percent | None


class Sensitivity(Contract):
    runs: int = 0
    flipped: int = 0
    scenarios: list[Flip] = Field(default_factory=list)


class VerdictResult(Contract):
    idea_id: str
    version: int
    run_id: str
    verdict: Verdict
    reason: str
    stability: Literal["STABLE", "BORDERLINE"] | None
    score: Percent | None
    confidence: Confidence | None
    gates: dict[str, Literal["pass", "fail", "unknown", "not_checked"]]
    weights: dict[Dimension, Percent]
    thresholds: Thresholds
    scores: list[DimensionScore]
    evidence: list[Evidence] = Field(default_factory=list)
    weakest_dimension: Dimension | None
    what_would_make_go: list[Proposal]
    what_if_reason: str | None
    sensitivity: Sensitivity
    versions: Versions
    duplicate: Duplicate | None = None
    legal_or_safety_blocker: str | None = None
    blocker_evidence_id: str | None = None


class TraceRecord(Contract):
    run_id: str
    step_id: int
    parent_step: int | None = None
    agent: str
    kind: Literal["tool_call", "llm_call", "decision"]
    tool: str | None = None
    input: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    output: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: Nonnegative = 0
    latency_ms: Nonnegative = 0
    retries: int = 0
    model: str | None = None
    cache_hit: bool = False
    error: str | None = None
    ts: datetime = Field(default_factory=now)
