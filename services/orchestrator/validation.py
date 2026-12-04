"""Run the first Validate slice with snapshot retrieval or an explicit replay."""

import json
import logging
from collections.abc import Callable, Iterable
from time import monotonic
from urllib.request import Request, urlopen

from services.contracts import (
    Dimension,
    DimensionScore,
    Evidence,
    Profile,
    TraceRecord,
    VerdictInput,
    VerdictRequest,
    VerdictResult,
)
from services.critic.rules import safe_evidence
from services.http_client import post_json
from services.kb.index import SearchHit, SearchQuery
from services.orchestrator.replay import replay_case
from services.profile.repository import Database
from services.validators.agents import AgentRun, ScoreBatch, run_agents
from services.verdict.engine import decide, load_rules

logger = logging.getLogger(__name__)


def scoring_client(service_url: str | None) -> Callable[[ScoreBatch], Iterable[AgentRun]]:
    if not service_url:
        return lambda batch: run_agents(batch, None)

    def score(batch: ScoreBatch) -> Iterable[AgentRun]:
        text = post_json(service_url.rstrip("/") + "/score-batch", batch.model_dump_json(), 45)
        return [AgentRun.model_validate(item) for item in json.loads(text)]

    return score


def knowledge_client(service_url: str | None) -> Callable[[str], list[Evidence]]:
    if service_url is None:
        return lambda query: []

    def search(query: str) -> list[Evidence]:
        request = Request(
            service_url.rstrip("/") + "/search",
            data=SearchQuery(query=query[:3500]).model_dump_json().encode(),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urlopen(request, timeout=4) as response:
            return [SearchHit.model_validate(item).evidence for item in json.loads(response.read(256_000))]

    return search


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
    def __init__(
        self, database: Database, verdict: Callable[[VerdictInput], VerdictResult],
        search: Callable[[str], list[Evidence]],
        score: Callable[[ScoreBatch], Iterable[AgentRun]],
    ):
        self.database = database
        self.verdict = verdict
        self.search = search
        self.score = score

    def trace(self, record: TraceRecord) -> None:
        self.database.add_trace(record)
        print(record.model_dump_json(), flush=True)

    def run(
        self, run_id: str, idea_id: str, profile: Profile, estimated_hours: float | None,
        query: str, replay: bool = False,
    ) -> None:
        if not self.database.claim_run(run_id):
            return
        start = monotonic()
        step_id = 1
        try:
            self.trace(TraceRecord(run_id=run_id, step_id=1, agent="intake", kind="decision",
                                   output={"profile_version": profile.version}))
            started_search = monotonic()
            retrieval_error = None
            public_evidence: list[Evidence] = []
            if not replay:
                try:
                    public_evidence = self.search(query)
                except (OSError, ValueError):
                    retrieval_error = "Evidence service unavailable."
            recorded = replay_case(run_id, idea_id, profile) if replay else None
            records, blocked = safe_evidence(public_evidence)
            step_id += 1
            self.trace(TraceRecord(
                run_id=run_id, step_id=step_id, parent_step=1, agent="evidence", kind="tool_call",
                tool="recorded_example" if replay else "search_kb",
                output={"retrieved": len(recorded.evidence if recorded else records), "synthetic": replay,
                        "blocked_injections": blocked},
                latency_ms=(monotonic() - started_search) * 1000, error=retrieval_error,
            ))
            if recorded is None:
                scored: dict[Dimension, DimensionScore] = {}
                if records:
                    try:
                        for agent in self.score(ScoreBatch(
                            idea=query[:4000], profile=profile, evidence=records, estimated_hours=estimated_hours,
                        )):
                            scored.update({score.dimension: score for score in agent.scores})
                            step_id += 1
                            self.trace(TraceRecord(
                                run_id=run_id, step_id=step_id, parent_step=2, agent=agent.agent,
                                kind="llm_call", tool="score", tokens_in=agent.tokens_in, tokens_out=agent.tokens_out,
                                cost_usd=agent.cost_usd, latency_ms=agent.latency_ms, retries=agent.retries,
                                model=next((item.model for item in agent.scores if item.model != "none"), None),
                                error=agent.error,
                                output={"fallback": agent.fallback, "prompt_version": "scoring@v1"},
                            ))
                    except (ValueError, OSError):
                        step_id += 1
                        self.trace(TraceRecord(
                            run_id=run_id, step_id=step_id, parent_step=2, agent="validators",
                            kind="tool_call", tool="score_batch", error="Validation agents unavailable.",
                        ))
                case = VerdictInput(
                    run_id=run_id, idea_id=idea_id, version=1, profile=profile, evidence=records,
                    estimated_hours=estimated_hours,
                    scores=[
                        scored.get(dimension) or DimensionScore(
                            dimension=dimension, score=None, confidence=0, evidence_ids=[],
                            features={"n_sources": len(records)},
                            reason=("No score was available for this dimension." if records
                                    else "No public evidence was retrieved."),
                            rubric_version=f"{dimension}@v1", model="none",
                        )
                        for dimension in Dimension
                    ],
                )
            else:
                case = recorded
            verdict = self.verdict(case)
            step_id += 1
            self.trace(TraceRecord(
                run_id=run_id, step_id=step_id, parent_step=2, agent="verdict_engine", kind="decision",
                input={"evidence_count": len(case.evidence)}, output={"verdict": verdict.verdict.value},
                latency_ms=(monotonic() - start) * 1000,
            ))
            self.database.store_verdict(verdict)
        except Exception as error:
            logger.error("Validation run %s failed (%s)", run_id, type(error).__name__)
            try:
                self.trace(TraceRecord(
                    run_id=run_id, step_id=step_id + 1, agent="orchestrator", kind="decision",
                    error="Validation could not complete.", latency_ms=(monotonic() - start) * 1000,
                ))
            finally:
                self.database.fail_run(run_id)
