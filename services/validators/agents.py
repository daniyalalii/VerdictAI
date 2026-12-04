import json
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic

from pydantic import Field

from services.contracts import (
    Contract,
    Dimension,
    DimensionScore,
    Evidence,
    Nonnegative,
    ProfileFields,
    Text,
)
from services.critic.rules import safe_evidence
from services.scoring_contracts import ScoreReply, ScoringRequest

GROUPS = {
    "demand_pain": (Dimension.DEMAND,),
    "competition_differentiation": (Dimension.COMPETITION, Dimension.DIFFERENTIATION),
    "feasibility_learning": (Dimension.FEASIBILITY, Dimension.LEARNING),
    "risk": (Dimension.RISK,),
}
ROOT = Path(__file__).resolve().parents[2]


class ScoreBatch(Contract):
    idea: Text
    profile: ProfileFields
    evidence: list[Evidence] = Field(max_length=100)
    estimated_hours: Nonnegative | None
    allow_hosted: bool = False


class AgentRun(Contract):
    agent: str
    scores: list[DimensionScore]
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: Nonnegative = 0
    latency_ms: Nonnegative = 0
    retries: int = 0
    fallback: bool = False
    blocked_injections: int = 0
    error: str | None = None


ScoreOne = Callable[[ScoringRequest], ScoreReply]


def budget() -> dict:
    return json.loads((ROOT / "config" / "budgets-v1.json").read_text(encoding="utf-8"))


def score_request(batch: ScoreBatch, dimension: Dimension, records: list[Evidence]) -> ScoringRequest:
    features: dict[str, int | float | str | bool | None] = {
        "n_sources": len({entry.origin_id or entry.card_id for entry in records}),
        "n_platforms": len({entry.source for entry in records}),
        "n_cards": len({entry.card_id for entry in records}),
        "estimated_hours": batch.estimated_hours,
        "available_hours": batch.profile.available_hours,
        "team_size": batch.profile.team_size,
    }
    dimensions_using_profile = (Dimension.FEASIBILITY, Dimension.RISK, Dimension.LEARNING)
    fit = batch.profile.model_dump() if dimension in dimensions_using_profile else {}
    return ScoringRequest(
        dimension=dimension, idea=batch.idea, student_fit=fit, evidence=records, features=features,
        allow_hosted=batch.allow_hosted,
    )


def abstention(dimension: Dimension, reason: str, features: dict) -> DimensionScore:
    return DimensionScore(
        dimension=dimension, score=None, confidence=0, evidence_ids=[], features=features,
        reason=reason, rubric_version=f"{dimension}@v1", model="none",
    )


def run_agents(batch: ScoreBatch, score: ScoreOne | None) -> Iterator[AgentRun]:
    config = budget()
    records, blocked = safe_evidence(batch.evidence)
    records = records[:config["max_evidence_items"]]
    dimensions = sum(len(dimensions) for dimensions in GROUPS.values())
    attempts = config["max_local_attempts"]
    if batch.allow_hosted:
        attempts += config["max_hosted_attempts"]
    reservation = dimensions * attempts * (
        config["max_estimated_input_tokens_per_attempt"] + config["max_output_tokens_per_attempt"]
    )
    allowed = (
        dimensions <= config["scorer_dimensions"] and reservation <= config["max_total_scoring_tokens"]
    )

    def run_one(agent: str, dimensions: tuple[Dimension, ...]) -> AgentRun:
        start = monotonic()
        result = AgentRun(agent=agent, scores=[])
        for dimension in dimensions:
            if not allowed or not records or score is None:
                reason = "No admissible sources." if not records else "Scoring budget or model unavailable."
                result.scores.append(abstention(dimension, reason, {"n_sources": len(records)}))
                continue
            request = score_request(batch, dimension, records)
            try:
                reply = score(request)
            except (OSError, ValueError):
                reply = ScoreReply(judgment=None, rubric_version=f"{dimension}@v1",
                                   prompt_version="scoring@v1", error="Scorer unavailable or timed out.")
            result.tokens_in += reply.tokens_in
            result.tokens_out += reply.tokens_out
            result.cost_usd += reply.cost_usd
            result.retries += reply.retries
            result.fallback |= reply.fallback
            judgment = reply.judgment
            if (
                judgment is None or not set(judgment.evidence_ids) <= {entry.evidence_id for entry in records}
                or reply.rubric_version != f"{dimension}@v1" or not reply.model
            ):
                result.error = reply.error or "Invalid scorer result."
                result.scores.append(abstention(dimension, result.error, request.features))
                continue
            result.scores.append(DimensionScore(
                dimension=dimension, score=judgment.score, confidence=judgment.confidence,
                evidence_ids=judgment.evidence_ids, features=request.features, reason=judgment.reason,
                rubric_version=reply.rubric_version, model=reply.model,
            ))
        result.latency_ms = (monotonic() - start) * 1000
        return result

    with ThreadPoolExecutor(max_workers=len(GROUPS)) as pool:
        pending = [pool.submit(run_one, agent, dimensions) for agent, dimensions in GROUPS.items()]
        for index, future in enumerate(as_completed(pending)):
            result = future.result()
            if index == 0:
                result.blocked_injections = blocked
            yield result
