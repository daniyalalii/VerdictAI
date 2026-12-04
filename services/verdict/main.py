import os
from pathlib import Path

from fastapi import FastAPI
from pydantic import Field

from services.contracts import Change, Contract, Objection, VerdictInput, VerdictResult
from services.verdict.engine import (
    BASE_RULES,
    apply_objections,
    decide,
    load_rules,
    with_what_if,
)


class VerdictRequest(Contract):
    case: VerdictInput
    objections: list[Objection] = Field(default_factory=list, max_length=30)


class WhatIfRequest(VerdictRequest):
    changes: list[Change] = Field(max_length=30)


rules = load_rules(Path(os.environ.get("VERDICT_RULES_PATH", str(BASE_RULES))))
app = FastAPI(title="VerdictAI verdict engine")


@app.get("/health")
@app.get("/ready")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/verdict")
def verdict(request: VerdictRequest) -> VerdictResult:
    return decide(apply_objections(request.case, request.objections), rules)


@app.post("/whatif")
def what_if(request: WhatIfRequest) -> VerdictResult:
    return with_what_if(apply_objections(request.case, request.objections), rules, request.changes)
