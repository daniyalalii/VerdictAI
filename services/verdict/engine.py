"""Deterministic verdict rules from Project.pdf section 5."""

from math import fsum, isclose
from pathlib import Path
from typing import Literal, Self
from urllib.parse import parse_qsl, urlencode, urlsplit

from pydantic import model_validator

from services.contracts import (
    Change,
    Contract,
    Dimension,
    DimensionScore,
    Flip,
    Goal,
    Objection,
    Percent,
    Proposal,
    Sensitivity,
    Thresholds,
    Verdict,
    VerdictInput,
    VerdictResult,
    Versions,
)

FLOORED = tuple(dimension for dimension in Dimension if dimension != Dimension.LEARNING)
BASE_RULES = Path(__file__).resolve().parents[2] / "config" / "verdict-v1.json"
GateStatus = Literal["pass", "fail", "unknown", "not_checked"]
PERTURBATIONS: tuple[tuple[Literal["up", "down"], float, float], ...] = (
    ("up", 1.2, 1.0), ("down", 0.8, -1.0),
)


class Rules(Contract):
    versions: Versions
    thresholds: Thresholds
    weights: dict[Goal, dict[Dimension, Percent]]

    @model_validator(mode="after")
    def check_weights(self) -> Self:
        if set(self.weights) != set(Goal):
            raise ValueError("A weight preset is required for every goal")
        for weights in self.weights.values():
            if set(weights) != set(Dimension) or not isclose(fsum(weights.values()), 100):
                raise ValueError("Weights must include all six dimensions and sum to 100")
            if 100 in weights.values():
                raise ValueError("A single dimension cannot hold all weight")
        return self


def load_rules(path: Path = BASE_RULES) -> Rules:
    return Rules.model_validate_json(path.read_text(encoding="utf-8"))


def scores_by_dimension(request: VerdictInput) -> dict[Dimension, DimensionScore]:
    return {item.dimension: item for item in request.scores}


def independent_origins(request: VerdictInput) -> tuple[int, int]:
    origins: dict[str, set[str]] = {}
    for evidence in request.evidence:
        url = urlsplit(str(evidence.url))
        identity_query = sorted(
            (name, value) for name, value in parse_qsl(url.query)
            if not name.casefold().startswith("utm_") and name.casefold() not in {"fbclid", "gclid"}
        )
        key = evidence.origin_id or f"{url.netloc.lower()}{url.path.rstrip('/')}?{urlencode(identity_query)}"
        origins.setdefault(key, set()).add(evidence.source.strip().casefold())
    platforms = set().union(*origins.values())
    # A cross-posted origin cannot be the sole representative of both platforms.
    return len(origins), min(len(platforms), len(origins))


def limit(value: float, maximum: float) -> float:
    return max(0.0, min(maximum, value))


def apply_objections(request: VerdictInput, objections: list[Objection]) -> VerdictInput:
    known = {item.evidence_id for item in request.evidence}
    accepted: dict[Dimension, set[tuple[str, frozenset[str]]]] = {
        dimension: set() for dimension in Dimension
    }
    for objection in objections:
        references = frozenset(objection.evidence_ids)
        if objection.supported and references <= known:
            accepted[objection.dimension].add((" ".join(objection.claim.casefold().split()), references))
    scores = []
    for item in request.scores:
        count = len(accepted[item.dimension])
        if item.score is not None and count:
            item = item.model_copy(update={
                "score": limit(item.score - min(1.0, count * 0.5), 5),
                "confidence": limit(item.confidence - count * 0.1, 1),
            })
        scores.append(item)
    return request.model_copy(update={"scores": scores})


def classify(
    scores: dict[Dimension, float], weights: dict[Dimension, float], thresholds: Thresholds,
) -> tuple[Verdict, float]:
    total = limit(fsum(weights[name] * scores[name] for name in Dimension) / 5, 100)
    if total < thresholds.T_no:
        return Verdict.NO_GO, total
    if total >= thresholds.T_go and all(scores[name] >= thresholds.floor for name in FLOORED):
        return Verdict.GO, total
    return Verdict.PIVOT, total


def perturb_weights(
    weights: dict[Dimension, float], focus: Dimension, factor: float,
) -> dict[Dimension, float]:
    remainder = 100 - weights[focus]
    revised = min(100.0, weights[focus] * factor)
    return {
        name: revised if name == focus else weight * (100 - revised) / remainder
        for name, weight in weights.items()
    }


def decide(request: VerdictInput, rules: Rules) -> VerdictResult:
    entries = scores_by_dimension(request)
    gates: dict[str, GateStatus] = dict.fromkeys(
        ("evidence", "feasibility", "risk", "duplicate"), "not_checked"
    )
    weights = {name: rules.weights[request.profile.goal][name] for name in Dimension}
    weakest = min(
        (name for name in Dimension if entries[name].score is not None),
        key=lambda name: float(entries[name].score or 0),
        default=None,
    )

    def result(verdict: Verdict, reason: str, score: float | None = None,
               confidence: float | None = None, sensitivity: Sensitivity | None = None,
               ) -> VerdictResult:
        stability: Literal["STABLE", "BORDERLINE"] | None = None
        if sensitivity is not None:
            stability = "BORDERLINE" if sensitivity.flipped else "STABLE"
        return VerdictResult(
            idea_id=request.idea_id, version=request.version, run_id=request.run_id,
            verdict=verdict, reason=reason, stability=stability, score=score, confidence=confidence,
            gates=gates, weights=weights, thresholds=rules.thresholds,
            scores=[entries[name] for name in Dimension], evidence=request.evidence,
            weakest_dimension=weakest,
            what_would_make_go=[], what_if_reason=None,
            sensitivity=sensitivity or Sensitivity(), versions=rules.versions,
        )

    origins, platforms = independent_origins(request)
    gates["evidence"] = "pass" if origins >= 3 and platforms >= 2 else "fail"
    if gates["evidence"] == "fail":
        return result(
            Verdict.INSUFFICIENT,
            f"Found {origins} independent sources on {platforms} platforms. Need at least 3 on 2.",
        )

    available = request.profile.available_hours
    effort = request.estimated_hours
    gates["feasibility"] = "unknown" if effort is None else ("fail" if effort > available else "pass")
    if effort is not None and effort > available:
        return result(Verdict.NO_GO, f"Needs {effort - available:g} more person-hours.")

    gates["risk"] = "fail" if request.legal_or_safety_blocker else "pass"
    if request.legal_or_safety_blocker:
        return result(Verdict.NO_GO, f"Legal or safety blocker: {request.legal_or_safety_blocker}.")

    differentiation = entries[Dimension.DIFFERENTIATION].score
    gates["duplicate"] = "pass"
    if request.duplicate and (differentiation is None or differentiation < 3):
        gates["duplicate"] = "fail"
        return result(Verdict.NO_GO, f"Existing same-user product: {request.duplicate.name}.")

    if effort is None:
        return result(Verdict.INSUFFICIENT, "Estimated build effort is unknown.")
    missing = [name.value for name in Dimension if entries[name].score is None]
    if missing:
        return result(Verdict.INSUFFICIENT, f"Missing evidence-backed scores for {', '.join(missing)}.")

    scores = {name: float(entries[name].score or 0) for name in Dimension}
    confidence = 0.7 * fsum(item.confidence for item in entries.values()) / 6
    confidence += 0.3 * min(1, origins / 5)
    verdict, total = classify(scores, weights, rules.thresholds)
    if confidence < 0.5:
        return result(Verdict.INSUFFICIENT, "Overall confidence is below 0.5.", total, confidence)

    scenarios: list[Flip] = []
    runs = 0
    least_confident = min(Dimension, key=lambda name: entries[name].confidence)
    for focus in Dimension:
        for direction, factor, delta in PERTURBATIONS:
            changed_weights = perturb_weights(weights, focus, factor)
            alternate, score = classify(scores, changed_weights, rules.thresholds)
            runs += 1
            if alternate != verdict:
                scenarios.append(Flip(
                    dimension=focus, adjustment="weight", direction=direction, verdict=alternate, score=score,
                ))
            if focus == least_confident:
                revised_score = limit(scores[focus] + delta, 5)
                if revised_score == scores[focus]:
                    continue
                changed_scores = {**scores, focus: revised_score}
                alternate, changed_total = classify(changed_scores, weights, rules.thresholds)
                reported_score: float | None = changed_total
                if request.duplicate and focus == Dimension.DIFFERENTIATION and revised_score < 3:
                    alternate, reported_score = Verdict.NO_GO, None
                runs += 1
                if alternate != verdict:
                    scenarios.append(Flip(
                        dimension=focus, adjustment="score", direction=direction,
                        verdict=alternate, score=reported_score,
                    ))

    reason = {
        Verdict.GO: "Meets the GO threshold and the five score floors.",
        Verdict.NO_GO: "Overall score is below the minimum threshold.",
        Verdict.PIVOT: f"Weakest dimension: {weakest}.",
    }[verdict]
    return result(verdict, reason, total, confidence, Sensitivity(
        runs=runs, flipped=len(scenarios), scenarios=scenarios,
    ))


def with_what_if(request: VerdictInput, rules: Rules, changes: list[Change]) -> VerdictResult:
    result = decide(request, rules)
    if result.verdict == Verdict.GO and result.stability == "STABLE":
        return result.model_copy(update={"what_if_reason": "The current verdict is already STABLE GO."})
    feasible = []
    for change in changes:
        effort = change.revised_build_hours
        if effort is None:
            effort = request.estimated_hours
        if effort is None or effort + change.estimated_change_hours > request.profile.available_hours:
            continue
        scores = [
            item.model_copy(update={"score": change.proposed_score})
            if item.dimension == change.dimension and item.score is not None else item
            for item in request.scores
        ]
        simulated = request.model_copy(update={"estimated_hours": effort, "scores": scores})
        prediction = decide(simulated, rules)
        reaches_target = prediction.verdict == Verdict.GO and (
            result.verdict != Verdict.GO or prediction.stability == "STABLE"
        )
        if reaches_target and prediction.score is not None and prediction.stability is not None:
            feasible.append(Proposal(
                **change.model_dump(), new_score=prediction.score,
                new_verdict=prediction.verdict, stability=prediction.stability,
            ))
    if not feasible:
        return result.model_copy(update={"what_if_reason": "Available candidates or evidence do not support a feasible GO."})
    smallest = min(feasible, key=lambda proposal: (proposal.estimated_change_hours, proposal.change))
    return result.model_copy(update={"what_would_make_go": [smallest]})
