from typing import Literal

from pydantic import Field

from services.contracts import (
    Contract,
    Evidence,
    Nonnegative,
    ProfileFields,
    Text,
    Verdict,
)


class Gap(Contract):
    claim: Text
    niche: Text
    evidence_id: Text


class Niche(Contract):
    name: Text
    coverage: int
    trend: Literal["rising", "flat", "saturated"]
    monthly_mentions: dict[str, int]
    monthly_launches: dict[str, int]
    slope: float


class AnalysisRequest(Contract):
    evidence: list[Evidence] = Field(max_length=100)
    niche: str | None = Field(default=None, max_length=80)


class Analysis(Contract):
    niches: list[Niche]
    gaps: list[Gap]


class IdeationRequest(Contract):
    analysis: Analysis
    profile: ProfileFields
    evidence: list[Evidence] = Field(max_length=100)


class Proposal(Contract):
    title: Text
    idea: Text
    niche: Text
    gap: Gap
    estimated_hours: Nonnegative


class DebateDecision(Contract):
    round: int
    evidence_id: Text
    disposition: Literal["advances", "defeated", "unsupported", "unfit"]
    gap_evidence_id: Text | None = None


class Debate(Contract):
    proposals: list[Proposal] = Field(max_length=3)
    decisions: list[DebateDecision] = Field(max_length=3)


class Recommendation(Contract):
    idea_id: str
    run_id: str
    title: str
    verdict: Verdict
    reason: str
    score: float | None
    gap: Gap
