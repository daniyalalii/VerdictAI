import os
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI
from pydantic import Field

from services.contracts import Contract
from services.http_client import post_json
from services.scout_contracts import FetchRequest, FetchResult


class ScoutRequest(Contract):
    requests: list[FetchRequest] = Field(min_length=1, max_length=3)


app = FastAPI(title="VerdictAI public scouts")


@app.get("/health")
@app.get("/ready")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/scout")
def scout(request: ScoutRequest) -> list[FetchResult]:
    url = os.environ.get("VERDICT_TOOL_URL", "http://tools:8000").rstrip("/") + "/fetch"

    def fetch(item: FetchRequest) -> FetchResult:
        try:
            return FetchResult.model_validate_json(post_json(url, item.model_dump_json(), 42))
        except (OSError, ValueError):
            return FetchResult(source=item.source, cards=[], error="Scout source timed out or returned invalid data.")

    with ThreadPoolExecutor(max_workers=3) as workers:
        return list(workers.map(fetch, request.requests))
