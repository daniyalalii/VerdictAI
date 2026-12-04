import asyncio
import json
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

from services.contracts import (
    Contract,
    Nonnegative,
    Profile,
    ProfileFields,
    VerdictResult,
)
from services.orchestrator import replay
from services.orchestrator.validation import (
    Validation,
    knowledge_client,
    scoring_client,
    verdict_client,
)
from services.profile.identity import Identity, token_digest
from services.profile.repository import Database

WEB = Path(__file__).with_name("web")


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


class RunStatus(Contract):
    run_id: str
    idea_id: str
    version: int
    status: Literal["queued", "running", "completed", "failed"]
    result: VerdictResult | None = None


class SavedVersion(Contract):
    version: int
    text: str
    created_at: str
    profile: Profile
    run_id: str
    status: str
    result: VerdictResult | None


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
) -> FastAPI:
    database = Database(location)
    identity = Identity(database)
    validation = Validation(
        database, verdict_client(verdict_url), knowledge_client(kb_url), scoring_client(validators_url),
    )
    limiter = RateLimiter()
    bearer = HTTPBearer(auto_error=False)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        await run_in_threadpool(database.migrate)
        yield

    app = FastAPI(title="VerdictAI", lifespan=lifespan)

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
        if request.url.path.startswith(("/auth", "/profile", "/validate", "/runs", "/ideas", "/compare")):
            response.headers["Cache-Control"] = "no-store"
        return response

    def owner(
        credential: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> str:
        user_id = database.session_owner(token_digest(credential.credentials)) if credential else None
        if not user_id:
            raise HTTPException(401, "Sign in first", headers={"WWW-Authenticate": "Bearer"})
        return user_id

    def require_run(user_id: str, run_id: str) -> RunStatus:
        row = database.run(user_id, run_id)
        if row is None:
            raise HTTPException(404, "Run unavailable")
        return RunStatus.model_validate(row)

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
        return database.profile(user_id)

    @app.put("/profile")
    def update_profile(fields: ProfileFields, user_id: Annotated[str, Depends(owner)]) -> Profile:
        return database.update_profile(user_id, fields)

    def queue_run(idea: IdeaInput, tasks: BackgroundTasks, user_id: str, recorded: bool = False) -> RunStatus:
        limiter.check(f"validate:{user_id}", 8)
        saved = database.profile(user_id)
        if saved is None:
            raise HTTPException(409, "Save a profile before validating an idea")
        run_id, idea_id = uuid4().hex, uuid4().hex
        database.create_run(run_id, idea_id, saved, idea.title.strip(), idea.description.strip())
        tasks.add_task(
            validation.run, run_id, idea_id, saved, idea.estimated_hours,
            f"{idea.title} {idea.description}", recorded,
        )
        return RunStatus(run_id=run_id, idea_id=idea_id, version=1, status="queued")

    @app.get("/app-config")
    def config() -> dict[str, bool]:
        return {"replay_enabled": replay_enabled}

    @app.post("/validate", status_code=202)
    def validate(idea: IdeaInput, tasks: BackgroundTasks, user_id: Annotated[str, Depends(owner)]) -> RunStatus:
        return queue_run(idea, tasks, user_id)

    @app.post("/demo/replay", status_code=202)
    def demo(tasks: BackgroundTasks, user_id: Annotated[str, Depends(owner)]) -> RunStatus:
        if not replay_enabled:
            raise HTTPException(404, "Replay unavailable")
        return queue_run(IdeaInput(title=replay.TITLE, description=replay.DESCRIPTION), tasks, user_id, recorded=True)

    @app.get("/runs/{run_id}")
    def status(run_id: str, user_id: Annotated[str, Depends(owner)]) -> RunStatus:
        return require_run(user_id, run_id)

    @app.get("/runs/{run_id}/events")
    async def events(
        run_id: str, user_id: Annotated[str, Depends(owner)],
        last_event_id: Annotated[int, Header(ge=0)] = 0,
    ) -> StreamingResponse:
        await run_in_threadpool(require_run, user_id, run_id)

        async def stream() -> AsyncIterator[str]:
            cursor = last_event_id
            deadline = monotonic() + 55
            while monotonic() < deadline:
                run = await run_in_threadpool(require_run, user_id, run_id)
                records = await run_in_threadpool(database.trace, run_id, cursor)
                for record in records:
                    cursor = record.step_id
                    yield f"id: {cursor}\nevent: trace\ndata: {record.model_dump_json()}\n\n"
                if run.status in ("completed", "failed"):
                    yield f"event: done\ndata: {json.dumps({'status': run.status})}\n\n"
                    return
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
)
