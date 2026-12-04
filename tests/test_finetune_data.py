import json

import pytest
from pydantic import ValidationError

from jobs.finetune.data import Example, check


def row(example_id="one", idea_id="idea-1", split="train", checked=False):
    return {
        "id": example_id, "idea_id": idea_id, "split": split, "dimension": "risk",
        "evidence_ids": ["card-1#c0"], "hand_checked": checked, "checked_by": "Fixture labeler" if checked else None,
        "messages": [
            {"role": "system", "content": "Score risk using the rubric."},
            {"role": "user", "content": "IDEA: A planner EVIDENCE: card-1#c0 uses public course dates"},
            {"role": "assistant", "content": json.dumps({
                "score": 4, "confidence": 0.8, "evidence_ids": ["card-1#c0"], "reason": "Only public course dates.",
            })},
        ],
    }


def test_split_validation_rejects_same_idea_and_reserved_ideas():
    train = Example.model_validate(row())
    test = Example.model_validate(row("two", split="test", checked=True))
    with pytest.raises(ValueError, match="split leakage"):
        check([train, test], set(), minimums=False)
    with pytest.raises(ValueError, match="Reserved verdict-tuning"):
        check([train], {train.idea_id}, minimums=False)


def test_human_test_labels_and_dataset_minimums_are_enforced():
    with pytest.raises(ValidationError, match="hand-checked"):
        Example.model_validate(row(split="test"))
    with pytest.raises(ValueError, match="Need 300"):
        check([Example.model_validate(row())], set())
