"""Run the first Validate slice with snapshot retrieval or an explicit replay."""

import json
import logging
from collections.abc import Callable, Iterable
from time import monotonic
from urllib.request import Request, urlopen

from services.contracts import (
    Change,
    Dimension,
    DimensionScore,
    Evidence,
    TraceRecord,
    VerdictInput,
    VerdictRequest,
    VerdictResult,
    WhatIfRequest,
)
from services.critic.rules import safe_evidence
from services.http_client import post_json
from services.kb.index import ImportResult, SearchHit, SearchQuery
from services.orchestrator.replay import replay_case
from services.profile.repository import Database
from services.scout_contracts import FetchRequest, FetchResult
from services.validators.agents import AgentRun, ScoreBatch, budget, run_agents
from services.verdict.engine import (
    decide,
    independent_origins,
    load_rules,
    with_what_if,
)

logger = logging.getLogger(__name__)


def scout_client(scout_url: str | None, kb_url: str | None) -> Callable[[str], int] | None:
    if not scout_url or not kb_url:
        return None

    def refresh(niche: str) -> int:
        sources: tuple = ("hackernews", "github", "producthunt")
        allowed_topics = {"education", "accessibility", "health", "productivity", "energy", "devtools", "logistics"}
        topic = niche.casefold() if niche.casefold() in allowed_topics else "devtools"
        request = json.dumps({"requests": [
            FetchRequest(source=source, niche=topic, limit=5).model_dump(mode="json") for source in sources
        ]})
        response = json.loads(post_json(scout_url.rstrip("/") + "/scout", request, 24))
        cards = [card for raw in response for card in FetchResult.model_validate(raw).cards]
        if not cards:
            return 0
        body = json.dumps({"cards": [card.model_dump(mode="json") for card in cards]})
        report = ImportResult.model_validate_json(post_json(kb_url.rstrip("/") + "/scout-import", body, 5))
        return sum((report.added, report.updated, report.deduplicated))

    return refresh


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


def what_if_client(service_url: str | None) -> Callable[[VerdictInput, list[Change]], VerdictResult]:
    if not service_url:
        rules = load_rules()
        return lambda case, changes: with_what_if(case, rules, changes)

    def calculate(case: VerdictInput, changes: list[Change]) -> VerdictResult:
        result = post_json(service_url.rstrip("/") + "/whatif",
                           WhatIfRequest(case=case, changes=changes).model_dump_json(), 5)
        return VerdictResult.model_validate_json(result)

    return calculate


def change_candidates(case: VerdictInput) -> list[Change]:
    titles = {
        Dimension.DEMAND: "Target the user group with the strongest recurring problem.",
        Dimension.COMPETITION: "Narrow the scope to an underserved user segment.",
        Dimension.DIFFERENTIATION: "Focus the first version on an unmet workflow existing products lack.",
        Dimension.FEASIBILITY: "Limit the first release to one core workflow and cut optional integrations.",
        Dimension.RISK: "Use locally stored, non-sensitive inputs and remove external dependencies.",
        Dimension.LEARNING: "Include one demonstrable feature that practices a target skill.",
    }
    return [
        Change(
            change=titles[entry.dimension], dimension=entry.dimension, proposed_score=min(5, entry.score + 1),
            estimated_change_hours=2,
            revised_build_hours=(
                min(case.estimated_hours, case.profile.available_hours * 0.8)
                if case.estimated_hours is not None and entry.dimension == Dimension.FEASIBILITY else None
            ),
        )
        for entry in case.scores if entry.score is not None and entry.score < 5
    ]


class Validation:
    def __init__(
        self, database: Database, verdict: Callable[[VerdictInput], VerdictResult],
        search: Callable[[str], list[Evidence]],
        score: Callable[[ScoreBatch], Iterable[AgentRun]],
        what_if: Callable[[VerdictInput, list[Change]], VerdictResult],
        scout: Callable[[str], int] | None = None,
    ):
        self.database = database
        self.verdict = verdict
        self.search = search
        self.score = score
        self.what_if = what_if
        self.scout = scout

    def trace(self, record: TraceRecord) -> None:
        self.database.add_trace(record)
        print(record.model_dump_json(), flush=True)

    def run(self, run_id: str) -> None:
        if not self.database.claim_run(run_id):
            return
        start = monotonic()
        step_id = 0
        try:
            args = self.database.run_args(run_id)
            profile = args["profile"]
            query = f"{args['title']} {args['text']}"
            idea_id = args["idea_id"]
            workflow = self.database.workflow(run_id)
            replay = workflow.get("replay", False)
            estimated_hours = workflow.get("estimated_hours")
            prior_trace = self.database.trace(run_id, 0)
            if prior_trace:
                step_id = prior_trace[-1].step_id
            else:
                step_id = 1
                self.trace(TraceRecord(run_id=run_id, step_id=step_id, agent="intake", kind="decision",
                                       output={"profile_version": profile.version}))
            if workflow.get("review") is not None:
                self.review(run_id, args, workflow, step_id)
                return
            started_search = monotonic()
            retrieval_error = None
            public_evidence: list[Evidence] = workflow.get("evidence") or []
            if not replay and workflow.get("evidence") is None:
                try:
                    public_evidence = self.search(query)
                    origins, platforms = independent_origins(public_evidence)
                    if self.scout and (origins < 3 or platforms < 2) and budget()["max_searches"] >= 2:
                        topic = profile.interests[0] if profile.interests else "devtools"
                        received = self.scout(topic)
                        step_id += 1
                        self.trace(TraceRecord(
                            run_id=run_id, step_id=step_id, parent_step=1, agent="scouts",
                            kind="tool_call", tool="scout_public", output={"received": received},
                        ))
                        if received:
                            public_evidence = self.search(query)
                except (OSError, ValueError):
                    retrieval_error = "Evidence service unavailable."
            recorded = replay_case(run_id, idea_id, profile) if replay else None
            records, blocked = safe_evidence(public_evidence)
            step_id += 1
            self.trace(TraceRecord(
                run_id=run_id, step_id=step_id, parent_step=1, agent="evidence", kind="tool_call",
                tool="recorded_example" if replay else (
                    "reuse_search" if workflow.get("evidence") is not None else "search_kb"
                ),
                output={"retrieved": len(recorded.evidence if recorded else records), "synthetic": replay,
                        "blocked_injections": blocked},
                latency_ms=(monotonic() - started_search) * 1000, error=retrieval_error,
            ))
            if recorded is None:
                origins, platforms = independent_origins(records)
                enough = origins >= 3 and platforms >= 2
                costly = enough and workflow.get("hosted_requested") and not workflow.get("approval")
                question = "How many total team person-hours would this idea take to build?"
                if enough and estimated_hours is None:
                    self.pause(run_id, step_id + 1, records, question=question)
                    return
                if costly and estimated_hours is not None and estimated_hours <= profile.available_hours:
                    self.pause(run_id, step_id + 1, records, estimate=budget()["max_hosted_cost_usd"])
                    return
                scored: dict[Dimension, DimensionScore] = {}
                if enough and estimated_hours is not None and estimated_hours <= profile.available_hours:
                    try:
                        for agent in self.score(ScoreBatch(
                            idea=query[:4000], profile=profile, evidence=records, estimated_hours=estimated_hours,
                            allow_hosted=workflow.get("approval") == "approve",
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
                    run_id=run_id, idea_id=idea_id, version=args["version"], profile=profile, evidence=records,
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
            verdict = self.what_if(case, change_candidates(case)) if recorded is None else self.what_if(case, [
                Change(change="Narrow the scope to an underserved user segment.", dimension=Dimension.COMPETITION,
                       proposed_score=3, estimated_change_hours=4),
            ])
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

    def pause(
        self, run_id: str, step_id: int, records: list[Evidence], question: str | None = None,
        estimate: float | None = None,
    ) -> None:
        self.trace(TraceRecord(
            run_id=run_id, step_id=step_id, parent_step=2, agent="orchestrator", kind="decision",
            output={"paused": True, "question": question, "estimate_usd": estimate},
        ))
        self.database.pause(run_id, records, question=question, estimate=estimate)

    def review(self, run_id: str, args: dict, workflow: dict, step_id: int) -> None:
        base_run = self.database.run(args["profile"].user_id, workflow["base_run_id"])
        if not base_run or base_run["result"] is None:
            raise ValueError("Base verdict unavailable")
        base: VerdictResult = base_run["result"]
        dimension = Dimension(workflow["review"]["dimension"])
        scores = [
            entry if entry.dimension != dimension else entry.model_copy(update={
                "score": None, "evidence_ids": [], "confidence": 0,
                "reason": "Removed after the critic could not verify the challenged claim.",
            })
            for entry in base.scores
        ]
        case = VerdictInput(
            profile=args["profile"], scores=scores, evidence=base.evidence,
            estimated_hours=workflow.get("estimated_hours"), run_id=run_id,
            idea_id=base.idea_id, version=args["version"],
        )
        self.trace(TraceRecord(
            run_id=run_id, step_id=step_id + 1, parent_step=1, agent="critic", kind="decision",
            output={"supported": False, "dimension": dimension.value},
        ))
        result = self.verdict(case)
        self.trace(TraceRecord(
            run_id=run_id, step_id=step_id + 2, parent_step=step_id + 1, agent="verdict_engine",
            kind="decision", output={"verdict": result.verdict.value},
        ))
        self.database.store_verdict(result)
