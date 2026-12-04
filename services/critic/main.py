from fastapi import FastAPI
from pydantic import Field

from services.contracts import Contract, Evidence, Text
from services.critic.rules import safe_evidence, supports_quote


class Claim(Contract):
    text: Text
    evidence_ids: list[str] = Field(max_length=8)


class CheckRequest(Contract):
    claims: list[Claim] = Field(max_length=20)
    evidence: list[Evidence] = Field(max_length=100)


class CheckResult(Contract):
    supported: list[bool]
    blocked_injections: int


app = FastAPI(title="VerdictAI critic")


@app.get("/health")
@app.get("/ready")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/check")
def check(request: CheckRequest) -> CheckResult:
    records, blocked = safe_evidence(request.evidence)
    return CheckResult(
        supported=[supports_quote(claim.text, claim.evidence_ids, records) for claim in request.claims],
        blocked_injections=blocked,
    )
