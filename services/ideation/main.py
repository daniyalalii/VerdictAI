from fastapi import FastAPI

from services.discovery_contracts import Debate, IdeationRequest
from services.ideation.debate import debate

app = FastAPI(title="VerdictAI idea generator")


@app.get("/health")
@app.get("/ready")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ideate")
def ideate(request: IdeationRequest) -> Debate:
    return debate(request)
