import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool

from services.cache import Cache
from services.orchestrator.discovery import Discovery, analyst_client, ideation_client
from services.orchestrator.validation import (
    Validation,
    knowledge_client,
    scoring_client,
    scout_client,
    verdict_client,
    what_if_client,
)
from services.profile.repository import Database

logger = logging.getLogger(__name__)


def create_app(database: Database, validation: Validation, discovery: Discovery) -> FastAPI:
    async def worker() -> None:
        while True:
            try:
                pending = await run_in_threadpool(database.pending_runs)
                for run_id, discover, niche in pending:
                    if discover:
                        await run_in_threadpool(discovery.run, run_id, niche)
                    else:
                        await run_in_threadpool(validation.run, run_id)
            except Exception as error:
                logger.error("Workflow polling failed (%s)", type(error).__name__)
            await asyncio.sleep(0.75)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        await run_in_threadpool(database.migrate)
        running = asyncio.create_task(worker())
        try:
            yield
        finally:
            running.cancel()
            await asyncio.gather(running, return_exceptions=True)

    app = FastAPI(title="VerdictAI workflow worker", lifespan=lifespan)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> dict[str, str]:
        with database.connection() as connection:
            connection.execute("SELECT 1 FROM migrations")
        return {"status": "ok"}

    return app


def runtime() -> FastAPI:
    database = Database(os.environ.get("VERDICT_DATABASE", "var/verdictai.sqlite3"))
    kb = os.environ.get("VERDICT_KB_URL")
    verdict = os.environ.get("VERDICT_SERVICE_URL")
    validation = Validation(
        database, verdict_client(verdict), knowledge_client(kb), scoring_client(os.environ.get("VERDICT_VALIDATORS_URL")),
        what_if_client(verdict), scout_client(os.environ.get("VERDICT_SCOUT_URL"), kb),
        cache=Cache(os.environ.get("VERDICT_REDIS_URL")), kb_url=kb, verdict_url=verdict,
        agentops_url=os.environ.get("VERDICT_AGENTOPS_URL"),
    )
    discovery = Discovery(database, validation, analyst_client(os.environ.get("VERDICT_ANALYST_URL")),
                          ideation_client(os.environ.get("VERDICT_IDEATION_URL")))
    return create_app(database, validation, discovery)


app = runtime()
