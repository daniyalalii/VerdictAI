from fastapi import FastAPI

from services.analyst.trends import analyze
from services.discovery_contracts import Analysis, AnalysisRequest

app = FastAPI(title="VerdictAI niche analyst")


@app.get("/health")
@app.get("/ready")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze")
def report(request: AnalysisRequest) -> Analysis:
    return analyze(request)
