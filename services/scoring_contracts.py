from pydantic import Field

from services.contracts import (
    Confidence,
    Contract,
    Dimension,
    Evidence,
    Nonnegative,
    Score,
    Text,
)

SCORING_PROMPT_VERSION = "scoring@v2"


class ScoringRequest(Contract):
    dimension: Dimension
    idea: Text
    student_fit: dict[str, str | int | float | list[str] | None]
    evidence: list[Evidence] = Field(min_length=1, max_length=8)
    features: dict[str, int | float | str | bool | None]
    allow_hosted: bool = False


class Judgment(Contract):
    score: Score
    confidence: Confidence
    evidence_ids: list[str] = Field(min_length=1, max_length=8)
    reason: Text
    gate_claim: "GateClaim | None" = None


class GateClaim(Contract):
    name: str = Field(min_length=2, max_length=160)
    evidence_id: Text
    quote: str = Field(min_length=12, max_length=1000)


class ScoreReply(Contract):
    judgment: Judgment | None
    rubric_version: str
    prompt_version: str
    model: str | None = None
    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)
    cost_usd: Nonnegative = 0
    retries: int = Field(default=0, ge=0)
    fallback: bool = False
    error: str | None = None


class ChatMessage(Contract):
    role: str
    content: str = Field(max_length=40_000)


class HostedRequest(Contract):
    messages: list[ChatMessage] = Field(min_length=2, max_length=2)


class Completion(Contract):
    text: str = Field(max_length=8192)
    model: Text
    tokens_in: int = Field(ge=0)
    tokens_out: int = Field(ge=0)
    cost_usd: Nonnegative = 0
