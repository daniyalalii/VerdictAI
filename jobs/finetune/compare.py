"""Compare base, merged and hosted inference on the same human-checked records."""

import argparse
import json
from collections.abc import Callable
from pathlib import Path
from statistics import mean
from time import monotonic

from jobs.finetune.data import Example, check, read, reserved
from services.http_client import chat_completion, post_json
from services.scoring_contracts import Completion, HostedRequest, Judgment


def measure(examples: list[Example], call: Callable[[HostedRequest], Completion]) -> tuple[dict, dict[str, float]]:
    costs = []
    timings = []
    errors: dict[str, float] = {}
    valid = cited = 0
    for example in examples:
        started = monotonic()
        price = 0.0
        try:
            completion = call(HostedRequest(messages=example.messages[:2]))
            price = completion.cost_usd
            json.loads(completion.text)
            valid += 1
            result = Judgment.model_validate_json(completion.text)
            if set(result.evidence_ids) <= set(example.evidence_ids):
                cited += 1
                errors[example.id] = abs(result.score - example.judgment.score)
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            pass
        timings.append((monotonic() - started) * 1000)
        costs.append(price)
    return ({
        "examples": len(examples), "scored": len(errors),
        "human_score_mae": mean(errors.values()) if errors else None,
        "within_one_rate": sum(error <= 1 for error in errors.values()) / len(examples),
        "valid_json_rate": valid / len(examples), "real_citation_rate": cited / len(examples),
        "mean_latency_ms": mean(timings), "mean_cost_usd": mean(costs),
    }, errors)


def local(endpoint: str, model: str) -> Callable[[HostedRequest], Completion]:
    return lambda request: Completion.model_validate(chat_completion(
        endpoint, model, [item.model_dump() for item in request.messages], timeout=30,
    ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--verdict-labels", required=True, type=Path)
    parser.add_argument("--base-endpoint", required=True)
    parser.add_argument("--base-model", required=True)
    parser.add_argument("--tuned-endpoint", required=True)
    parser.add_argument("--tuned-model", required=True)
    parser.add_argument("--tool-url", required=True)
    args = parser.parse_args()
    all_rows = read(args.dataset)
    check(all_rows, reserved(args.verdict_labels))
    rows = [row for row in all_rows if row.split == "test"]
    base, base_errors = measure(rows, local(args.base_endpoint, args.base_model))
    tuned, tuned_errors = measure(rows, local(args.tuned_endpoint, args.tuned_model))
    endpoint = args.tool_url.rstrip("/") + "/hosted-score"
    hosted, _ = measure(rows, lambda request: Completion.model_validate_json(
        post_json(endpoint, request.model_dump_json(), 12),
    ))
    regressions = sorted(
        (key for key in base_errors.keys() & tuned_errors.keys() if tuned_errors[key] >= base_errors[key]),
        key=lambda key: (base_errors[key] - tuned_errors[key], key),
    )
    print(json.dumps({
        "base": base, "fine_tuned": tuned, "hosted": hosted,
        "non_improved_examples": [{"id": key, "base_error": base_errors[key], "tuned_error": tuned_errors[key]}
                                  for key in regressions],
    }, indent=2))
