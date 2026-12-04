"""Explicit, synthetic scores for the written worked example."""

from services.contracts import (
    Dimension,
    DimensionScore,
    Evidence,
    Profile,
    VerdictInput,
)

TITLE = "Practice project feedback queue"
DESCRIPTION = "A mock CS4032 idea that copies the workload assumptions of the portfolio example."

FIXTURE_QUOTES = (
    "Mock interview: classmates repeat questions about project milestones.",
    "Mock comparison: two teams already use generic review boards.",
    "Mock usability test: an offline feedback queue reduces waiting.",
    "Mock scope review: a basic queue fits a first full-stack release.",
    "Mock course survey: students want experience building asynchronous workflows.",
)


def replay_case(run_id: str, idea_id: str, profile: Profile) -> VerdictInput:
    evidence = [
        Evidence.model_validate({
            "evidence_id": f"fixture-{index}#c0", "card_id": f"fixture-{index}",
            "quote": quote, "source": "fixture-interview" if index < 2 else "fixture-notes",
            "url": f"https://example.test/verdictai-replay/{index}",
        })
        for index, quote in enumerate(FIXTURE_QUOTES)
    ]
    recorded = zip(Dimension, (3.5, 2, 3, 4, 3.5, 4.5), (0, 1, 2, 3, 3, 4), strict=True)
    scores = [
        DimensionScore(
            dimension=dimension, score=score,
            confidence=0.7 if dimension == Dimension.DEMAND else 0.85,
            evidence_ids=[evidence[index].evidence_id], features={"n_sources": len(evidence)},
            reason=f"Recorded simulation using {evidence[index].evidence_id}.",
            rubric_version=f"{dimension}@v1", model="fixture@v1",
        )
        for dimension, score, index in recorded
    ]
    return VerdictInput(
        idea_id=idea_id, version=1, run_id=run_id, profile=profile,
        evidence=evidence, scores=scores, estimated_hours=160,
    )
