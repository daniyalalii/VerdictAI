import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from services.contracts import Contract, Dimension, Text
from services.scoring_contracts import ChatMessage, Judgment


class Example(Contract):
    id: Text
    idea_id: Text
    dimension: Dimension
    evidence_ids: list[str] = Field(min_length=1, max_length=8)
    split: Literal["train", "validation", "test"]
    hand_checked: bool = False
    checked_by: str | None = None
    messages: list[ChatMessage] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def check_messages(self) -> Self:
        if [message.role for message in self.messages] != ["system", "user", "assistant"]:
            raise ValueError("Each row needs system, user and assistant messages in that order")
        if self.hand_checked != bool(self.checked_by and self.checked_by.strip()):
            raise ValueError("Hand-checked rows need a real reviewer name")
        if self.split == "test" and not self.hand_checked:
            raise ValueError("Every test row must be hand-checked")
        if not set(self.judgment.evidence_ids) <= set(self.evidence_ids):
            raise ValueError("Assistant cites evidence absent from this example")
        if any(evidence not in self.messages[1].content for evidence in self.evidence_ids):
            raise ValueError("Each supplied evidence ID must appear in the user message")
        return self

    @property
    def judgment(self) -> Judgment:
        return Judgment.model_validate_json(self.messages[-1].content)


def read(path: Path) -> list[Example]:
    rows = []
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            if line.strip():
                try:
                    rows.append(Example.model_validate_json(line))
                except ValueError:
                    raise ValueError(f"Invalid example at {path}:{line_number}") from None
    return rows


def check(rows: list[Example], reserved_ideas: set[str], minimums: bool = True) -> dict:
    if len({row.id for row in rows}) != len(rows):
        raise ValueError("Example IDs must be unique")
    idea_splits: dict[str, str] = {}
    crossovers = set()
    for row in rows:
        other = idea_splits.setdefault(row.idea_id, row.split)
        if row.split != other:
            crossovers.add(row.idea_id)
        if row.idea_id in reserved_ideas:
            raise ValueError(f"Reserved verdict-tuning idea is in scorer data: {row.idea_id}")
    if crossovers:
        raise ValueError("Idea split leakage: " + ", ".join(sorted(crossovers)))
    counts = Counter(row.split for row in rows)
    levels = {(row.dimension, round(row.judgment.score)) for row in rows if row.split == "train"}
    required = {(dimension, level) for dimension in Dimension for level in range(6)}
    if minimums and (counts["train"] < 300 or counts["test"] < 60 or not counts["validation"] or required - levels):
        raise ValueError("Need 300 training examples spanning all dimension/level bins, 60 checked test examples and a validation split")
    return {
        "examples": len(rows), "ideas": len(idea_splits), "splits": dict(counts), "train_bins": len(levels),
        "human_checked_test": sum(row.hand_checked for row in rows if row.split == "test"),
    }


def reserved(path: Path) -> set[str]:
    records = json.loads(path.read_text(encoding="utf-8"))
    return {record["idea_id"] for record in records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate the training corpus and split boundaries")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--verdict-labels", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(check(read(args.dataset), reserved(args.verdict_labels)), indent=2))
