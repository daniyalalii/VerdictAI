import os
from hashlib import sha256
from pathlib import Path

from fastapi import FastAPI

from services.contracts import VerdictRequest, VerdictResult, WhatIfRequest
from services.verdict.engine import (
    BASE_RULES,
    apply_objections,
    decide,
    load_rules,
    with_what_if,
)

rules = load_rules(Path(os.environ.get("VERDICT_RULES_PATH", str(BASE_RULES))))
app = FastAPI(title="VerdictAI verdict engine")


@app.get("/health")
@app.get("/ready")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/policy")
def policy() -> dict[str, str]:
    return {"revision": sha256(rules.model_dump_json().encode()).hexdigest()}


@app.post("/verdict")
def verdict(request: VerdictRequest) -> VerdictResult:
    return decide(apply_objections(request.case, request.objections), rules)


@app.post("/whatif")
def what_if(request: WhatIfRequest) -> VerdictResult:
    return with_what_if(apply_objections(request.case, request.objections), rules, request.changes)
