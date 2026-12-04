"""Run the first Validate slice with an explicitly empty evidence provider."""

import logging
from collections.abc import Callable
from time import monotonic
from urllib.request import Request, urlopen

from services.contracts import (
    Dimension,
    DimensionScore,
    Profile,
    TraceRecord,
    VerdictInput,
    VerdictResult,
)
from services.orchestrator.replay import replay_case
from services.profile.repository import Database
from services.verdict.engine import decide, load_rules
from services.verdict.main import VerdictRequest

logger = logging.getLogger(__name__)


def verdict_client(service_url: str | None) -> Callable[[VerdictInput], VerdictResult]:
    if service_url is None:
        rules = load_rules()
        return lambda case: decide(case, rules)

    def call(case: VerdictInput) -> VerdictResult:
        request = Request(
            service_url.rstrip("/") + "/verdict",
            data=VerdictRequest(case=case).model_dump_json().encode(),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urlopen(request, timeout=5) as response:
            return VerdictResult.model_validate_json(response.read(256_000))

    return call


class Validation:
    def __init__(self, database: Database, verdict: Callable[[VerdictInput], VerdictResult]):
        self.database = database
        self.verdict = verdict

    def trace(self, record: TraceRecord) -> None:
        self.database.add_trace(record)
        print(record.model_dump_json(), flush=True)

    def run(
        self, run_id: str, idea_id: str, profile: Profile, estimated_hours: float | None,
        replay: bool = False,
    ) -> None:
        if not self.database.claim_run(run_id):
            return
        start = monotonic()
        try:
            self.trace(TraceRecord(run_id=run_id, step_id=1, agent="intake", kind="decision",
                                   output={"profile_version": profile.version}))
            case = replay_case(run_id, idea_id, profile) if replay else VerdictInput(
                run_id=run_id, idea_id=idea_id, version=1, profile=profile, evidence=[],
                estimated_hours=estimated_hours,
                scores=[
                    DimensionScore(
                        dimension=dimension, score=None, confidence=0, evidence_ids=[],
                        features={"n_sources": 0}, reason="No public evidence was retrieved.",
                        rubric_version=f"{dimension}@v1", model="none",
                    )
                    for dimension in Dimension
                ],
            )
            self.trace(TraceRecord(
                run_id=run_id, step_id=2, parent_step=1, agent="evidence", kind="tool_call",
                tool="recorded_example" if replay else "empty_development_corpus",
                output={"retrieved": len(case.evidence), "synthetic": replay},
            ))
            verdict = self.verdict(case)
            self.trace(TraceRecord(
                run_id=run_id, step_id=3, parent_step=2, agent="verdict_engine", kind="decision",
                input={"evidence_count": len(case.evidence)}, output={"verdict": verdict.verdict.value},
                latency_ms=(monotonic() - start) * 1000,
            ))
            self.database.store_verdict(verdict)
        except Exception as error:
            logger.error("Validation run %s failed (%s)", run_id, type(error).__name__)
            try:
                self.trace(TraceRecord(
                    run_id=run_id, step_id=4, agent="orchestrator", kind="decision",
                    error="Validation could not complete.", latency_ms=(monotonic() - start) * 1000,
                ))
            finally:
                self.database.fail_run(run_id)
