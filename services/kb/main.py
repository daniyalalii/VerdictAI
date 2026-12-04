import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool

from services.kb.index import Coverage, Index, SearchHit, SearchQuery


def create_app(path: Path) -> FastAPI:
    index = Index(path)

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

    @app.post("/search")
    def search(query: SearchQuery) -> list[SearchHit]:
        return index.search(query)

    return app


app = create_app(Path(os.environ.get("VERDICT_KB_PATH", "var/kb.sqlite3")))
