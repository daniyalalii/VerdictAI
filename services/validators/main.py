import os

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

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

    @app.post("/score-batch", response_model=list[AgentRun])
    def batch(request: ScoreBatch, http: Request) -> list[AgentRun] | StreamingResponse:
        if "application/x-ndjson" in http.headers.get("accept", ""):
            return StreamingResponse(
                (agent.model_dump_json() + "\n" for agent in run_agents(request, score)),
                media_type="application/x-ndjson",
            )
        return list(run_agents(request, score))

    return app


app = create_app(score_client(os.environ.get("VERDICT_SCORER_URL")))
