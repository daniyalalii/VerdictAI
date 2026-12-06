from collections.abc import Callable
from uuid import uuid4

from services.analyst.trends import analyze
from services.contracts import TraceRecord, Verdict
from services.discovery_contracts import (
    Analysis,
    AnalysisRequest,
    Debate,
    IdeationRequest,
    Recommendation,
)
from services.http_client import post_json
from services.ideation.debate import debate
from services.orchestrator.validation import Validation
from services.profile.repository import Database

VERDICT_ORDER = {Verdict.GO: 0, Verdict.PIVOT: 1, Verdict.INSUFFICIENT: 2, Verdict.NO_GO: 3}


def analyst_client(url: str | None) -> Callable[[AnalysisRequest], Analysis]:
    if not url:
        return analyze
    endpoint = url.rstrip("/") + "/analyze"
    return lambda request: Analysis.model_validate_json(post_json(endpoint, request.model_dump_json(), 5))


def ideation_client(url: str | None) -> Callable[[IdeationRequest], Debate]:
    if not url:
        return debate
    endpoint = url.rstrip("/") + "/ideate"
    return lambda request: Debate.model_validate_json(post_json(endpoint, request.model_dump_json(), 5))


class Discovery:
    def __init__(
        self, database: Database, validation: Validation,
        analyst: Callable[[AnalysisRequest], Analysis], ideation: Callable[[IdeationRequest], Debate],
    ):
        self.database = database
        self.validation = validation
        self.analyst = analyst
        self.ideation = ideation

    def run(self, run_id: str, niche: str | None) -> None:
        if not self.database.claim_run(run_id):
            return
        step = 0

        def record(agent: str, **output) -> None:
            nonlocal step
            step += 1
            self.validation.trace(TraceRecord(
                run_id=run_id, step_id=step, parent_step=step - 1 or None,
                agent=agent, kind="decision", output=output,
            ))

        try:
            args = self.database.run_args(run_id)
            profile = args["profile"]
            terms = niche or " ".join(profile.interests[:3] or profile.skills[:3] or ["student projects"])
            records = self.validation.search(f"{terms} missing manual difficult problem")
            record("knowledge_base", retrieved=len(records), niche_requested=niche is not None)
            analysis = self.analyst(AnalysisRequest(evidence=records, niche=niche))
            record("niche_analyst", niches=len(analysis.niches), gaps=len(analysis.gaps))
            generated = self.ideation(IdeationRequest(analysis=analysis, profile=profile, evidence=records))
            for outcome in generated.decisions:
                record("ideator_gap_analyst_skeptic", round=outcome.round, evidence_id=outcome.evidence_id,
                       disposition=outcome.disposition, gap_evidence_id=outcome.gap_evidence_id)
            recommendations = []
            for idea in generated.proposals:
                child_id, idea_id = uuid4().hex, uuid4().hex
                self.database.create_run(child_id, idea_id, profile, idea.title, idea.idea, idea.estimated_hours,
                                         source="generated", discover_parent=run_id)
                record("validate_proposal", child_run=child_id)
                self.validation.run(child_id)
                child = self.database.run(profile.user_id, child_id)
                if child and child["result"]:
                    result = child["result"]
                    recommendations.append(Recommendation(
                        idea_id=idea_id, run_id=child_id, title=idea.title, verdict=result.verdict,
                        score=result.score, reason=result.reason, gap=idea.gap,
                    ))
            recommendations.sort(key=lambda entry: (VERDICT_ORDER[entry.verdict], -(entry.score or 0), entry.title))
            note = "Ranked by validation verdict and score." if recommendations else (
                "The available evidence did not support a project idea for this profile and niche."
            )
            self.database.complete_discovery(run_id, recommendations, note)
        except (OSError, ValueError, KeyError):
            record("discover", error="Discover could not complete.")
            self.database.fail_run(run_id)
