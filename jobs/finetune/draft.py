"""Draft annotation rows through M5 from explicit, approved public evidence inputs."""

import argparse
import json
from pathlib import Path
from typing import Literal

from services.contracts import Contract, Text
from services.critic.rules import safe_evidence
from services.http_client import post_json
from services.scorer.service import ROOT, messages_for
from services.scoring_contracts import (
    Completion,
    HostedRequest,
    Judgment,
    ScoringRequest,
)


class Candidate(Contract):
    id: Text
    idea_id: Text
    split: Literal["train", "validation", "test"]
    request: ScoringRequest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates", type=Path)
    parser.add_argument("--tool-url", required=True)
    parser.add_argument("--max-requests", type=int, required=True)
    args = parser.parse_args()
    if args.max_requests < 1:
        parser.error("Choose a positive request budget")
    count = 0
    with args.candidates.open(encoding="utf-8") as source:
        for line in source:
            if not line.strip():
                continue
            if count >= args.max_requests:
                break
            candidate = Candidate.model_validate_json(line)
            request = candidate.request
            evidence, _ = safe_evidence(request.evidence)
            if not evidence:
                continue
            rubric = json.loads((ROOT / "rubrics" / f"{request.dimension}-v1.json").read_text(encoding="utf-8"))
            messages = messages_for(request.model_copy(update={"evidence": evidence}), rubric)
            payload = HostedRequest(messages=messages).model_dump_json()
            count += 1
            completion = Completion.model_validate_json(post_json(
                args.tool_url.rstrip("/") + "/hosted-score", payload, 12,
            ))
            supplied = [entry.evidence_id for entry in evidence]
            try:
                label = Judgment.model_validate_json(completion.text)
            except ValueError:
                continue
            if not set(label.evidence_ids) <= set(supplied):
                continue
            print(json.dumps({
                "id": candidate.id, "idea_id": candidate.idea_id, "split": candidate.split,
                "dimension": request.dimension, "evidence_ids": supplied, "hand_checked": False, "checked_by": None,
                "messages": [entry.model_dump() for entry in messages] +
                [{"role": "assistant", "content": label.model_dump_json()}],
            }, ensure_ascii=False))


if __name__ == "__main__":
    main()
