import os

from fastapi import FastAPI

from services.http_client import post_json
from services.scoring_contracts import ScoreReply, ScoringRequest
from services.validators.agents import AgentRun, ScoreBatch, ScoreOne, run_agents


def score_client(service_url: str | None) -> ScoreOne | None:
    if not service_url:
        return None

    def call(request: ScoringRequest) -> ScoreReply:
        result = post_json(service_url.rstrip("/") + "/score", request.model_dump_json(), 32)
        return ScoreReply.model_validate_json(result)

    return call


def create_app(score: ScoreOne | None) -> FastAPI:
    app = FastAPI(title="VerdictAI validation agents")

    @app.get("/health")
    @app.get("/ready")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/score-batch")
    def batch(request: ScoreBatch) -> list[AgentRun]:
        return list(run_agents(request, score))

    return app


app = create_app(score_client(os.environ.get("VERDICT_SCORER_URL")))
