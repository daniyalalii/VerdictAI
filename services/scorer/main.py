import os

from fastapi import FastAPI

from services.http_client import chat_completion, post_json
from services.scorer.service import CompletionProvider, ScoringService
from services.scoring_contracts import (
    Completion,
    HostedRequest,
    ScoreReply,
    ScoringRequest,
)


def configured_service() -> ScoringService:
    local: CompletionProvider | None = None
    hosted: CompletionProvider | None = None
    endpoint = os.environ.get("VERDICT_MODEL_ENDPOINT")
    model = os.environ.get("VERDICT_MODEL_ID")
    tool = os.environ.get("VERDICT_TOOL_URL")
    if endpoint and model:
        def local_backend(messages):
            return Completion.model_validate(chat_completion(
                endpoint, model, [item.model_dump() for item in messages], timeout=12,
            ))

        local = local_backend
    if tool:
        def hosted_backend(messages):
            body = HostedRequest(messages=messages).model_dump_json()
            return Completion.model_validate_json(post_json(tool.rstrip("/") + "/hosted-score", body, 5))

        hosted = hosted_backend
    return ScoringService(local, hosted)


def create_app(service: ScoringService) -> FastAPI:
    app = FastAPI(title="VerdictAI scorer")

    @app.get("/health")
    @app.get("/ready")
    def health() -> dict[str, str]:
        return {"status": "ok", "backend": "configured" if service.local else "abstaining"}

    @app.post("/score")
    def score(request: ScoringRequest) -> ScoreReply:
        return service.score(request)

    return app


app = create_app(configured_service())
