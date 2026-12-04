"""Validate and ingest an explicitly supplied public snapshot."""

import argparse
import os
from pathlib import Path

from services.contracts import IdeaCard
from services.kb.index import Index


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="Path to the source IdeaCard JSONL snapshot")
    parser.add_argument("--index", default=os.environ.get("VERDICT_KB_DATABASE") or "var/kb.sqlite3")
    arguments = parser.parse_args()
    cards = []
    with arguments.snapshot.open(encoding="utf-8") as snapshot:
        for line_number, line in enumerate(snapshot, start=1):
            if line.strip():
                try:
                    card = IdeaCard.model_validate_json(line)
                except ValueError:
                    parser.error(f"Invalid idea card on JSONL line {line_number}")
                cards.append(card)
    index = Index(arguments.index)
    index.initialize()
    print(index.ingest(cards).model_dump_json(indent=2))


if __name__ == "__main__":
    main()
