"""Run the first Validate slice with snapshot retrieval or an explicit replay."""

import json
import logging
from collections.abc import Callable, Iterable
from hashlib import sha256
from time import monotonic
from urllib.request import Request, build_opener, urlopen

from pydantic import HttpUrl, TypeAdapter

from services.cache import Cache, content_key
from services.contracts import (
    Change,
    Dimension,
    DimensionScore,
    Duplicate,
    Evidence,
    TraceRecord,
    VerdictInput,
    VerdictRequest,
    VerdictResult,
    WhatIfRequest,
)
from services.critic.rules import safe_evidence
from services.evidence_urls import canonical_url
from services.http_client import NoRedirects, get_json, post_json
from services.kb.index import ImportResult, SearchHit, SearchQuery
from services.orchestrator.replay import replay_case
from services.profile.repository import Database
from services.replay_contracts import RecordedRun
from services.scout_contracts import FetchRequest, FetchResult
from services.validators.agents import GROUPS, AgentRun, ScoreBatch, budget, run_agents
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
            FetchRequest(source=source, niche=topic, limit=budget()["deep_search_cards_per_source"]).model_dump(mode="json")
            for source in sources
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
        request = Request(
            service_url.rstrip("/") + "/score-batch", data=batch.model_dump_json().encode(), method="POST",
            headers={"Content-Type": "application/json", "Accept": "application/x-ndjson"},
        )
        received = set()
        with build_opener(NoRedirects()).open(request, timeout=70) as response:
            if response.headers.get_content_type() == "application/x-ndjson":
                def results() -> Iterable[AgentRun]:
                    while line := response.readline(128_001):
                        if len(line) > 128_000:
                            raise ValueError("Scoring event exceeded its byte limit")
                        yield AgentRun.model_validate_json(line)
            else:
                # An older validator can still serve a batch during a rolling deployment.
                def results() -> Iterable[AgentRun]:
                    payload = response.read(256_001)
                    if len(payload) > 256_000:
                        raise ValueError("Scoring response exceeded its byte limit")
                    yield from TypeAdapter(list[AgentRun]).validate_json(payload)
            for agent in results():
                dimensions = GROUPS.get(agent.agent)
                if not dimensions or agent.agent in received or len(dimensions) != len(agent.scores):
                    raise ValueError("Unexpected scoring group")
                if set(dimensions) != {entry.dimension for entry in agent.scores}:
                    raise ValueError("Unexpected scoring dimensions")
                received.add(agent.agent)
                yield agent
            if received != set(GROUPS):
                raise ValueError("Scoring stream ended before all groups responded")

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
        with urlopen(request, timeout=12) as response:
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


def recording(case: VerdictInput, changes: list[Change], result: VerdictResult) -> RecordedRun:
    evidence = [
        item.model_copy(update={
            "quote": "Redacted source excerpt",
            "origin_id": sha256((item.origin_id or canonical_url(str(item.url))).encode()).hexdigest(),
            "url": HttpUrl("https://example.test/redacted"),
        })
        for item in case.evidence
    ]
    scores = [entry.model_copy(update={"features": {}, "reason": "Redacted score explanation"}) for entry in case.scores]
    redacted_case = case.model_copy(update={
        "profile": case.profile.model_copy(update={"user_id": "redacted", "skills": [], "interests": []}),
        "scores": scores, "evidence": evidence,
    })
    return RecordedRun(case=redacted_case, changes=changes, expected=result.model_copy(update={
        "scores": scores, "evidence": evidence,
    }))


class Validation:
    def __init__(
        self, database: Database, verdict: Callable[[VerdictInput], VerdictResult],
        search: Callable[[str], list[Evidence]],
        score: Callable[[ScoreBatch], Iterable[AgentRun]],
        what_if: Callable[[VerdictInput, list[Change]], VerdictResult],
        scout: Callable[[str], int] | None = None,
        cache: Cache | None = None,
        kb_url: str | None = None,
        verdict_url: str | None = None,
        agentops_url: str | None = None,
    ):
        self.database = database
        self.verdict = verdict
        self.search_service = search
        self.score = score
        self.what_if = what_if
        self.scout = scout
        self.cache = cache
        self.kb_url = kb_url
        self.verdict_url = verdict_url
        self.agentops_url = agentops_url

    def trace(self, record: TraceRecord) -> None:
        self.database.add_trace(record)
        print(record.model_dump_json(), flush=True)
        if self.agentops_url:
            try:
                post_json(self.agentops_url.rstrip("/") + "/trace", record.model_dump_json(), 0.8)
            except (OSError, ValueError):
                logger.warning("Trace mirror unavailable for run %s step %s", record.run_id, record.step_id)

    def search(self, query: str) -> list[Evidence]:
        return self.search_with_status(query)[0]

    def search_with_status(self, query: str) -> tuple[list[Evidence], bool]:
        key = None
        if self.cache and self.kb_url:
            try:
                version = json.loads(get_json(self.kb_url.rstrip("/") + "/revision", 1))["revision"]
                key = content_key("retrieval", [version, query])
                cached = self.cache.get(key)
                if cached is not None:
                    return TypeAdapter(list[Evidence]).validate_json(cached), True
            except (OSError, ValueError, KeyError):
                key = None
        records = self.search_service(query)
        if key and self.cache:
            self.cache.put(key, json.dumps([item.model_dump(mode="json") for item in records]), 300)
        return records, False

    def compute(self, case: VerdictInput, changes: list[Change]) -> tuple[VerdictResult, bool]:
        key = None
        if self.cache and self.verdict_url:
            try:
                policy = json.loads(get_json(self.verdict_url.rstrip("/") + "/policy", 1))["revision"]
                context = case.model_dump(
                    mode="json",
                    exclude={"run_id": True, "idea_id": True, "version": True,
                             "evidence": {"__all__": {"retrieved_at"}}},
                )
                key = content_key("verdict", [policy, context, [item.model_dump(mode="json") for item in changes]])
                payload = self.cache.get(key)
                if payload is not None:
                    stored = VerdictResult.model_validate_json(payload)
                    return stored.model_copy(update={
                        "run_id": case.run_id, "idea_id": case.idea_id,
                        "version": case.version, "evidence": case.evidence,
                    }), True
            except (OSError, ValueError, KeyError):
                key = None
        result = self.what_if(case, changes)
        if key and self.cache:
            self.cache.put(key, result.model_dump_json(), 300)
        return result, False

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
            limits = budget()
            retrieval_error = None
            cache_hit = False
            used_snapshot = workflow.get("evidence") is not None
            public_evidence: list[Evidence] = workflow.get("evidence") or []
            if not replay and workflow.get("evidence") is None:
                try:
                    public_evidence, cache_hit = self.search_with_status(query)
                except (OSError, ValueError):
                    retrieval_error = "Evidence service unavailable."
            recorded = replay_case(run_id, idea_id, profile) if replay else None
            records, blocked = safe_evidence(public_evidence)
            origins, platforms = independent_origins(records)
            enough = origins >= 3 and platforms >= 2
            deep = (
                not replay and not enough and workflow.get("deep_search_requested") and limits["max_searches"] >= 2
            )
            deep_approval = workflow.get("deep_search_approval")
            if deep and deep_approval == "approve" and self.scout and self.database.claim_deep_search(run_id):
                started_deep = monotonic()
                scout_error = None
                received = 0
                try:
                    topic = profile.interests[0] if profile.interests else "devtools"
                    received = self.scout(topic)
                    if received:
                        public_evidence, cache_hit = self.search_with_status(query)
                        used_snapshot = False
                        records, additional = safe_evidence(public_evidence)
                        blocked += additional
                except (OSError, ValueError):
                    scout_error = "Approved public search could not complete."
                step_id += 1
                self.trace(TraceRecord(
                    run_id=run_id, step_id=step_id, parent_step=1, agent="scouts",
                    kind="tool_call", tool="scout_public", output={"received": received, "approved": True},
                    latency_ms=(monotonic() - started_deep) * 1000, error=scout_error,
                ))
                origins, platforms = independent_origins(records)
                enough = origins >= 3 and platforms >= 2
            step_id += 1
            self.trace(TraceRecord(
                run_id=run_id, step_id=step_id, parent_step=1, agent="evidence", kind="tool_call",
                tool="recorded_example" if replay else (
                    "reuse_search" if used_snapshot else "search_kb"
                ),
                output={"retrieved": len(recorded.evidence if recorded else records), "synthetic": replay,
                        "blocked_injections": blocked},
                latency_ms=(monotonic() - started_search) * 1000, error=retrieval_error,
                cache_hit=cache_hit or used_snapshot,
            ))
            evidence_step = step_id
            decision_parent = evidence_step
            if recorded is None:
                if deep and self.scout and deep_approval is None:
                    self.pause(run_id, step_id + 1, records, estimate=limits["deep_search_estimate_usd"],
                               action="deep_search", estimate_requests=limits["deep_search_max_requests"])
                    return
                costly = enough and workflow.get("hosted_requested") and not workflow.get("approval")
                question = "How many total team person-hours would this idea take to build?"
                if enough and estimated_hours is None:
                    self.pause(run_id, step_id + 1, records, question=question)
                    return
                if costly and estimated_hours is not None and estimated_hours <= profile.available_hours:
                    self.pause(run_id, step_id + 1, records, estimate=limits["max_hosted_cost_usd"],
                               action="hosted_score")
                    return
                scored: dict[Dimension, DimensionScore] = {}
                duplicate = None
                blocker = None
                blocker_ref = None
                if enough and estimated_hours is not None and estimated_hours <= profile.available_hours:
                    step_id += 1
                    decision_parent = step_id
                    self.trace(TraceRecord(
                        run_id=run_id, step_id=step_id, parent_step=evidence_step, agent="validators",
                        kind="decision", tool="score_batch", output={"groups": len(GROUPS)},
                    ))
                    try:
                        for agent in self.score(ScoreBatch(
                            idea=query[:4000], profile=profile, evidence=records, estimated_hours=estimated_hours,
                            allow_hosted=workflow.get("approval") == "approve",
                        )):
                            scored.update({score.dimension: score for score in agent.scores})
                            if agent.duplicate:
                                duplicate = Duplicate(name=agent.duplicate.name, evidence_id=agent.duplicate.evidence_id)
                            if agent.blocker:
                                blocker = agent.blocker.name
                                blocker_ref = agent.blocker.evidence_id
                            step_id += 1
                            self.trace(TraceRecord(
                                run_id=run_id, step_id=step_id, parent_step=decision_parent, agent=agent.agent,
                                kind="llm_call", tool="score", tokens_in=agent.tokens_in, tokens_out=agent.tokens_out,
                                cost_usd=agent.cost_usd, latency_ms=agent.latency_ms, retries=agent.retries,
                                model=next((item.model for item in agent.scores if item.model != "none"), None),
                                error=agent.error,
                                output={"fallback": agent.fallback, "prompt_version": next(
                                    (entry.prompt_version for entry in agent.scores if entry.prompt_version), None,
                                )},
                            ))
                    except (ValueError, OSError):
                        step_id += 1
                        self.trace(TraceRecord(
                            run_id=run_id, step_id=step_id, parent_step=decision_parent, agent="validators",
                            kind="tool_call", tool="score_batch", error="Validation agents unavailable.",
                        ))
                case = VerdictInput(
                    run_id=run_id, idea_id=idea_id, version=args["version"], profile=profile, evidence=records,
                    estimated_hours=estimated_hours,
                    duplicate=duplicate, legal_or_safety_blocker=blocker, blocker_evidence_id=blocker_ref,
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
            changes = change_candidates(case) if recorded is None else [
                Change(change="Narrow the scope to an underserved user segment.", dimension=Dimension.COMPETITION,
                       proposed_score=3, estimated_change_hours=4),
            ]
            verdict, engine_hit = self.compute(case, changes)
            step_id += 1
            self.trace(TraceRecord(
                run_id=run_id, step_id=step_id, parent_step=decision_parent, agent="verdict_engine", kind="decision",
                input={"evidence_count": len(case.evidence)}, output={"verdict": verdict.verdict.value},
                latency_ms=(monotonic() - start) * 1000,
                cache_hit=engine_hit,
            ))
            self.database.store_verdict(verdict)
            if self.agentops_url:
                try:
                    post_json(self.agentops_url.rstrip("/") + "/recording",
                              recording(case, changes, verdict).model_dump_json(), 1)
                except (OSError, ValueError):
                    logger.warning("Decision recording unavailable for run %s", run_id)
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
        estimate: float | None = None, action: str | None = None, estimate_requests: int | None = None,
    ) -> None:
        self.trace(TraceRecord(
            run_id=run_id, step_id=step_id, parent_step=2, agent="orchestrator", kind="decision",
            output={"paused": True, "question": question, "estimate_usd": estimate,
                    "approval_action": action, "estimate_requests": estimate_requests},
        ))
        self.database.pause(run_id, records, question=question, estimate=estimate,
                            action=action, estimate_requests=estimate_requests)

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
            duplicate=base.duplicate, legal_or_safety_blocker=base.legal_or_safety_blocker,
            blocker_evidence_id=base.blocker_evidence_id,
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
