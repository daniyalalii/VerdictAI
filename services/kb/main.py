import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from pydantic import Field

from services.contracts import Contract, IdeaCard
from services.kb.index import Coverage, ImportResult, Index, SearchHit, SearchQuery


class ScoutImport(Contract):
    cards: list[IdeaCard] = Field(max_length=36)


def create_app(location: str | Path) -> FastAPI:
    index = Index(location)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        await run_in_threadpool(index.initialize)
        yield

    app = FastAPI(title="VerdictAI knowledge base", lifespan=lifespan)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> dict[str, str]:
        with index.database.connection() as db:
            db.execute("SELECT 1 FROM cards LIMIT 1")
        return {"status": "ok"}

    @app.get("/coverage")
    def coverage() -> Coverage:
        return index.coverage()

    @app.get("/revision")
    def revision() -> dict[str, str]:
        return {"revision": index.revision()}

    @app.post("/search")
    def search(query: SearchQuery) -> list[SearchHit]:
        return index.search(query)

    @app.post("/scout-import")
    def scout_import(request: ScoutImport) -> ImportResult:
        return index.ingest(request.cards)

    return app


app = create_app(os.environ.get("VERDICT_KB_DATABASE") or os.environ.get("VERDICT_KB_PATH", "var/kb.sqlite3"))
