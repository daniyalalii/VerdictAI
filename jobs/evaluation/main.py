"""Evaluate a fixed worked example locally or against the deployed engine."""

import argparse
import json

from eval.retrieval.run import evaluate
from services.contracts import Goal, Profile
from services.orchestrator.replay import replay_case
from services.orchestrator.validation import verdict_client


def run(service_url: str | None) -> dict:
    engine = verdict_client(service_url)
    base = Profile(
        user_id="evaluation", skills=["python"], hours_per_week=10, weeks_available=10,
        team_size=2, compute="laptop", goal=Goal.PORTFOLIO, interests=[],
    )
    worked = replay_case("evaluation-worked", "evaluation", base)
    solo = worked.model_copy(update={"profile": base.model_copy(update={"team_size": 1})})
    thin = worked.model_copy(update={"evidence": []})
    results = {
        "worked": engine(worked),
        "solo": engine(solo),
        "thin": engine(thin.model_copy(update={
            "scores": [entry.model_copy(update={"score": None, "confidence": 0.0, "evidence_ids": []})
                       for entry in thin.scores],
        })),
    }
    retrieval = evaluate()
    checks = {
        "worked_verdict": results["worked"].verdict == "GO",
        "worked_total": results["worked"].score == 70.5,
        "worked_borderline": results["worked"].stability == "BORDERLINE",
        "fit_changes_verdict": results["solo"].verdict == "NO-GO",
        "thin_abstains": results["thin"].verdict == "INSUFFICIENT_EVIDENCE",
        "retrieval_gate": retrieval["recall_at_3"] == 1.0 and retrieval["mrr_at_5"] == 1.0,
    }
    return {
        "engine": results["worked"].versions.engine, "data": "synthetic", "checks": checks,
        "passed": all(checks.values()), "retrieval": retrieval,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verdict-url")
    report = run(parser.parse_args().verdict_url)
    print(json.dumps(report, indent=2))
    if not report["passed"]:
        raise SystemExit("Evaluation regression")


if __name__ == "__main__":
    main()
