import asyncio
import json
import mimetypes
import os
import re
from collections import OrderedDict, deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import Field, SecretStr, field_validator

from services.cache import Cache
from services.contracts import (
    Contract,
    Dimension,
    Nonnegative,
    Profile,
    ProfileFields,
    VerdictResult,
)
from services.critic.main import CheckRequest, CheckResult, Claim
from services.critic.main import check as check_claims
from services.discovery_contracts import Recommendation
from services.http_client import post_json
from services.orchestrator import replay
from services.orchestrator.discovery import Discovery, analyst_client, ideation_client
from services.orchestrator.validation import (
    Validation,
    knowledge_client,
    scoring_client,
    scout_client,
    verdict_client,
    what_if_client,
)
from services.profile.client import IdentityAccess, IdentityClient, IdentityUnavailable
from services.profile.identity import Identity
from services.profile.repository import Database

WEB = Path(__file__).with_name("web")
mimetypes.add_type("application/javascript", ".mjs")
UI_API_REVISION = "verdictai-ui-v2"


class Credentials(Contract):
    email: str = Field(max_length=254)
    password: SecretStr = Field(min_length=10, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("Enter a valid email address")
        return normalized


class IdeaInput(Contract):
    title: str = Field(min_length=3, max_length=120, pattern=r"\S")
    description: str = Field(min_length=10, max_length=4000, pattern=r"\S")
    estimated_hours: Nonnegative | None = Field(default=None, le=100_000)
    request_hosted: bool = False
    request_deep_search: bool = False


class DiscoverInput(Contract):
    niche: str | None = Field(default=None, min_length=2, max_length=80, pattern=r"\S")


class RunStatus(Contract):
    run_id: str
    idea_id: str
    version: int
    status: Literal["queued", "running", "completed", "failed", "awaiting_answer", "awaiting_approval"]
    question: str | None = None
    estimate_usd: Nonnegative | None = None
    approval_action: Literal["hosted_score", "deep_search"] | None = None
    estimate_requests: int | None = None
    recommendations: list[Recommendation] | None = None
    note: str | None = None
    result: VerdictResult | None = None


class SavedVersion(Contract):
    version: int
    text: str
    created_at: str
    profile: Profile
    run_id: str
    status: str
    result: VerdictResult | None


class EstimateAnswer(Contract):
    estimated_hours: Nonnegative = Field(le=100_000)


class Approval(Contract):
    decision: Literal["approve", "decline"]
    action: Literal["hosted_score", "deep_search"] = "hosted_score"


class ChallengeRequest(Contract):
    version: int = Field(ge=1)
    dimension: Dimension


class ChallengeResult(Contract):
    supported: bool
    reason: str
    evidence_ids: list[str]
    revision: RunStatus | None = None


class ApplyProposal(Contract):
    version: int = Field(ge=1)
    proposal: int = Field(default=0, ge=0)


class RateLimiter:
    def __init__(self):
        self.windows: OrderedDict[str, deque[float]] = OrderedDict()
        self.lock = Lock()

    def check(self, key: str, maximum: int) -> None:
        timestamp = monotonic()
        with self.lock:
            window = self.windows.setdefault(key, deque())
            self.windows.move_to_end(key)
            if len(self.windows) > 10_000:
                self.windows.popitem(last=False)
            while window and window[0] <= timestamp - 60:
                window.popleft()
            if len(window) >= maximum:
                raise HTTPException(429, "Too many requests", headers={"Retry-After": "60"})
            window.append(timestamp)


def create_app(
    location: str, verdict_url: str | None = None, replay_enabled: bool = False,
    kb_url: str | None = None, validators_url: str | None = None,
    hosted_enabled: bool = False, critic_url: str | None = None,
    scout_url: str | None = None,
    analyst_url: str | None = None, ideation_url: str | None = None,
    cache_url: str | None = None, agentops_url: str | None = None,
    external_worker: bool = False,
    profile_url: str | None = None,
    deep_search_enabled: bool = False,
) -> FastAPI:
    database = Database(location)
    scout = scout_client(scout_url, kb_url)
    deep_available = deep_search_enabled and (external_worker or scout is not None)
    identity: IdentityAccess = IdentityClient(profile_url) if profile_url else Identity(database)
    validation = Validation(
        database, verdict_client(verdict_url), knowledge_client(kb_url), scoring_client(validators_url),
        what_if_client(verdict_url), scout,
        cache=Cache(cache_url) if cache_url else None, kb_url=kb_url, verdict_url=verdict_url, agentops_url=agentops_url,
    )
    discovery = Discovery(database, validation, analyst_client(analyst_url), ideation_client(ideation_url))
    limiter = RateLimiter()
    bearer = HTTPBearer(auto_error=False)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        await run_in_threadpool(database.migrate)
        yield

    app = FastAPI(title="VerdictAI", lifespan=lifespan)

    @app.exception_handler(IdentityUnavailable)
    async def identity_unavailable(_: Request, __: IdentityUnavailable) -> JSONResponse:
        return JSONResponse({"detail": "Account or profile service is unavailable."}, status_code=503)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
        details = [{"field": str(item["loc"][-1]), "message": item["msg"]} for item in error.errors()]
        return JSONResponse({"detail": details}, status_code=422)

    @app.middleware("http")
    async def response_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        if request.url.path.startswith(
            ("/auth", "/profile", "/validate", "/discover", "/runs", "/ideas", "/compare", "/demo", "/metrics")
        ):
            response.headers["Cache-Control"] = "no-store"
        return response

    def owner(
        credential: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> str:
        user_id = identity.owner(credential.credentials) if credential else None
        if not user_id:
            raise HTTPException(401, "Sign in first", headers={"WWW-Authenticate": "Bearer"})
        return user_id

    def require_run(user_id: str, run_id: str) -> RunStatus:
        row = database.run(user_id, run_id)
        if row is None:
            raise HTTPException(404, "Run unavailable")
        return RunStatus.model_validate(row)

    def enqueue(tasks: BackgroundTasks, run_id: str) -> None:
        if not external_worker:
            tasks.add_task(validation.run, run_id)

    def base_version(user_id: str, idea_id: str, version: int) -> SavedVersion:
        rows = database.versions(user_id, idea_id)
        if not rows:
            raise HTTPException(404, "Idea unavailable")
        if rows[0]["version"] != version or rows[0]["result"] is None:
            raise HTTPException(409, "Select the latest completed version")
        return SavedVersion.model_validate(rows[0])

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> dict[str, str]:
        with database.connection() as connection:
            connection.execute("SELECT 1 FROM migrations")
        return {"status": "ok"}

    @app.post("/auth/register", status_code=201)
    def register(request: Request, credentials: Credentials) -> dict[str, bool]:
        limiter.check(f"auth:{request.client.host if request.client else 'local'}", 12)
        if not identity.register(credentials.email, credentials.password.get_secret_value()):
            raise HTTPException(409, "This email is already registered")
        return {"registered": True}

    @app.post("/auth/login")
    def login(request: Request, credentials: Credentials) -> dict[str, str]:
        limiter.check(f"auth:{request.client.host if request.client else 'local'}", 12)
        token = identity.login(credentials.email, credentials.password.get_secret_value())
        if token is None:
            raise HTTPException(401, "Invalid email or password")
        return {"access_token": token, "token_type": "bearer"}

    @app.get("/profile")
    def profile(user_id: Annotated[str, Depends(owner)]) -> Profile | None:
        return identity.profile(user_id)

    @app.put("/profile")
    def update_profile(fields: ProfileFields, user_id: Annotated[str, Depends(owner)]) -> Profile:
        return identity.update_profile(user_id, fields)

    def queue_run(idea: IdeaInput, tasks: BackgroundTasks, user_id: str, recorded: bool = False) -> RunStatus:
        limiter.check(f"validate:{user_id}", 8)
        saved = identity.profile(user_id)
        if saved is None:
            raise HTTPException(409, "Save a profile before validating an idea")
        run_id, idea_id = uuid4().hex, uuid4().hex
        if idea.request_hosted and not hosted_enabled:
            raise HTTPException(409, "Hosted scoring is unavailable")
        if idea.request_deep_search and not deep_available:
            raise HTTPException(409, "Public deep search is unavailable")
        database.create_run(
            run_id, idea_id, saved, idea.title.strip(), idea.description.strip(),
            idea.estimated_hours, replay=recorded, hosted=idea.request_hosted, deep_search=idea.request_deep_search,
        )
        enqueue(tasks, run_id)
        return RunStatus(run_id=run_id, idea_id=idea_id, version=1, status="queued")

    @app.get("/app-config")
    def config() -> JSONResponse:
        return JSONResponse(
            {"api_revision": UI_API_REVISION, "replay_enabled": replay_enabled, "hosted_enabled": hosted_enabled,
             "deep_search_enabled": deep_available},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/validate", status_code=202)
    def validate(idea: IdeaInput, tasks: BackgroundTasks, user_id: Annotated[str, Depends(owner)]) -> RunStatus:
        return queue_run(idea, tasks, user_id)

    @app.post("/demo/replay", status_code=202)
    def demo(tasks: BackgroundTasks, user_id: Annotated[str, Depends(owner)]) -> RunStatus:
        if not replay_enabled:
            raise HTTPException(404, "Replay unavailable")
        return queue_run(IdeaInput(title=replay.TITLE, description=replay.DESCRIPTION), tasks, user_id, recorded=True)

    @app.post("/discover", status_code=202)
    def discover(
        request: DiscoverInput, tasks: BackgroundTasks, user_id: Annotated[str, Depends(owner)],
    ) -> RunStatus:
        limiter.check(f"discover:{user_id}", 3)
        profile = identity.profile(user_id)
        if profile is None:
            raise HTTPException(409, "Save a profile before discovering an idea")
        run_id, idea_id = uuid4().hex, uuid4().hex
        niche = request.niche.strip() if request.niche else None
        database.create_run(run_id, idea_id, profile, "Discover", niche or "General discovery",
                            source="generated", discovery=True, niche=niche)
        if not external_worker:
            tasks.add_task(discovery.run, run_id, niche)
        return require_run(user_id, run_id)

    @app.get("/runs/{run_id}")
    def status(run_id: str, user_id: Annotated[str, Depends(owner)]) -> RunStatus:
        return require_run(user_id, run_id)

    @app.get("/runs/{run_id}/trace")
    def trace(run_id: str, user_id: Annotated[str, Depends(owner)]):
        require_run(user_id, run_id)
        return database.trace(run_id, 0)

    @app.get("/metrics")
    def metrics(user_id: Annotated[str, Depends(owner)]) -> dict:
        return database.metrics(user_id)

    @app.post("/runs/{run_id}/answer", status_code=202)
    def answer(
        run_id: str, answer: EstimateAnswer, tasks: BackgroundTasks, user_id: Annotated[str, Depends(owner)],
    ) -> RunStatus:
        run = require_run(user_id, run_id)
        if run.status != "awaiting_answer" or not database.answer(run_id, answer.estimated_hours):
            raise HTTPException(409, "No clarification is awaiting an answer")
        enqueue(tasks, run_id)
        return require_run(user_id, run_id)

    @app.post("/runs/{run_id}/approve", status_code=202)
    def approve(
        run_id: str, approval: Approval, tasks: BackgroundTasks, user_id: Annotated[str, Depends(owner)],
    ) -> RunStatus:
        run = require_run(user_id, run_id)
        if run.status != "awaiting_approval" or not database.approve(run_id, approval.action, approval.decision):
            raise HTTPException(409, "This action is no longer awaiting approval")
        enqueue(tasks, run_id)
        return require_run(user_id, run_id)

    @app.get("/runs/{run_id}/events")
    async def events(
        run_id: str, user_id: Annotated[str, Depends(owner)],
        last_event_id: Annotated[int, Header(ge=0)] = 0,
    ) -> StreamingResponse:
        await run_in_threadpool(require_run, user_id, run_id)

        async def stream() -> AsyncIterator[str]:
            cursor = last_event_id
            deadline = monotonic() + 100
            last_output = monotonic()
            while monotonic() < deadline:
                run = await run_in_threadpool(require_run, user_id, run_id)
                records = await run_in_threadpool(database.trace, run_id, cursor)
                for record in records:
                    cursor = record.step_id
                    yield f"id: {cursor}\nevent: trace\ndata: {record.model_dump_json()}\n\n"
                    last_output = monotonic()
                if run.status in ("completed", "failed", "awaiting_answer", "awaiting_approval"):
                    yield f"event: done\ndata: {json.dumps({'status': run.status})}\n\n"
                    return
                if monotonic() - last_output >= 10:
                    yield ": keepalive\n\n"
                    last_output = monotonic()
                await asyncio.sleep(0.25)

        return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    @app.get("/ideas")
    def ideas(user_id: Annotated[str, Depends(owner)]) -> list[dict[str, str]]:
        return database.ideas(user_id)

    @app.get("/ideas/{idea_id}/versions")
    def versions(idea_id: str, user_id: Annotated[str, Depends(owner)]) -> list[SavedVersion]:
        rows = database.versions(user_id, idea_id)
        if not rows:
            raise HTTPException(404, "Idea unavailable")
        return [SavedVersion.model_validate(row) for row in rows]

    @app.post("/ideas/{idea_id}/challenge")
    def challenge(
        idea_id: str, challenge: ChallengeRequest, tasks: BackgroundTasks,
        user_id: Annotated[str, Depends(owner)],
    ) -> ChallengeResult:
        limiter.check(f"validate:{user_id}", 8)
        base = base_version(user_id, idea_id, challenge.version)
        assert base.result is not None
        entry = next(item for item in base.result.scores if item.dimension == challenge.dimension)
        if entry.score is None:
            raise HTTPException(409, "This dimension already abstained")
        request = CheckRequest(
            claims=[Claim(text=entry.reason, evidence_ids=entry.evidence_ids)], evidence=base.result.evidence,
        )
        try:
            if critic_url:
                payload = post_json(critic_url.rstrip("/") + "/check", request.model_dump_json(), 4)
                checked = CheckResult.model_validate_json(payload)
            else:
                checked = check_claims(request)
        except (OSError, ValueError):
            raise HTTPException(503, "Claim checker unavailable") from None
        if checked.supported == [True]:
            return ChallengeResult(supported=True, reason="The claim appears in the cited source.",
                                   evidence_ids=entry.evidence_ids)
        workflow = database.workflow(base.run_id)
        estimate = 160 if workflow.get("replay") else workflow.get("estimated_hours")
        run_id = uuid4().hex
        revision = database.revision(user_id, idea_id, base.version, run_id, base.text, estimate,
                                     review={"dimension": challenge.dimension.value})
        if revision is None:
            raise HTTPException(409, "The idea already has a newer version")
        enqueue(tasks, run_id)
        return ChallengeResult(
            supported=False, reason="The critic could not verify the claim against the cited quotes.",
            evidence_ids=entry.evidence_ids, revision=require_run(user_id, run_id),
        )

    @app.post("/ideas/{idea_id}/whatif", status_code=202)
    def apply_proposal(
        idea_id: str, change: ApplyProposal, tasks: BackgroundTasks, user_id: Annotated[str, Depends(owner)],
    ) -> RunStatus:
        limiter.check(f"validate:{user_id}", 8)
        base = base_version(user_id, idea_id, change.version)
        assert base.result is not None
        if change.proposal >= len(base.result.what_would_make_go):
            raise HTTPException(404, "Proposal unavailable")
        proposal = base.result.what_would_make_go[change.proposal]
        revised_text = f"{base.text}\n\nScope change: {proposal.change}"
        if len(revised_text) > 4000:
            raise HTTPException(409, "The proposed revision exceeds the idea description limit")
        workflow = database.workflow(base.run_id)
        original_estimate = 160 if workflow.get("replay") else workflow.get("estimated_hours")
        estimated = proposal.revised_build_hours if proposal.revised_build_hours is not None else original_estimate
        if estimated is not None:
            estimated += proposal.estimated_change_hours
        run_id = uuid4().hex
        if database.revision(user_id, idea_id, base.version, run_id, revised_text, estimated) is None:
            raise HTTPException(409, "The idea already has a newer version")
        enqueue(tasks, run_id)
        return require_run(user_id, run_id)

    @app.get("/compare")
    def compare(left: str, right: str, user_id: Annotated[str, Depends(owner)]) -> dict[str, VerdictResult]:
        first, second = require_run(user_id, left).result, require_run(user_id, right).result
        if first is None or second is None:
            raise HTTPException(409, "Both runs need completed verdicts")
        return {"left": first, "right": second}

    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app


app = create_app(
    os.environ.get("VERDICT_DATABASE", "var/verdictai.sqlite3"),
    os.environ.get("VERDICT_SERVICE_URL"),
    os.environ.get("VERDICT_REPLAY_ENABLED") == "1",
    os.environ.get("VERDICT_KB_URL"),
    os.environ.get("VERDICT_VALIDATORS_URL"),
    os.environ.get("VERDICT_HOSTED_ENABLED") == "1",
    os.environ.get("VERDICT_CRITIC_URL"),
    os.environ.get("VERDICT_SCOUT_URL"),
    os.environ.get("VERDICT_ANALYST_URL"),
    os.environ.get("VERDICT_IDEATION_URL"),
    os.environ.get("VERDICT_REDIS_URL"),
    os.environ.get("VERDICT_AGENTOPS_URL"),
    os.environ.get("VERDICT_EXTERNAL_WORKER") == "1",
    os.environ.get("VERDICT_PROFILE_URL"),
    os.environ.get("VERDICT_DEEP_SEARCH_ENABLED") == "1",
)
