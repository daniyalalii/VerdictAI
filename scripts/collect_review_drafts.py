"""Collect a private, local three-source sample to support review drafts.

The sample is not an approved or frozen corpus and is written only under var/.
Credentials are loaded from .env but never displayed or written to output.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from services.kb.index import Index
from services.scout_contracts import FetchRequest
from services.tools.egress import Egress


def load_env() -> None:
    for line in Path(".env").read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator and key and key not in os.environ:
            os.environ[key.strip()] = value.strip().strip("\"'")


def main() -> None:
    load_env()
    sources = {"hackernews", "github", "producthunt"}
    collector = Egress(sources, {
        "github": os.environ.get("GITHUB_PUBLIC_API_TOKEN"),
        "producthunt": os.environ.get("PRODUCTHUNT_PUBLIC_TOKEN"),
        "hackernews": None,
    })
    index_path = Path("var/review-draft-index.sqlite3")
    index = Index(index_path)
    index.initialize()
    cursors = {"hackernews": "2025:0", "github": "1", "producthunt": None}
    counts = {source: 0 for source in sources}
    failures = []
    # Build a sizeable review pool while respecting Egress's robots and request intervals.
    for _ in range(30):
        progressed = False
        for source in ("hackernews", "github", "producthunt"):
            if counts[source] >= 45:
                continue
            result = collector.fetch(FetchRequest(source=source, niche="devtools", cursor=cursors[source], limit=10))
            if result.error:
                failures.append({"source": source, "error": result.error})
                continue
            if result.cards:
                index.ingest(result.cards)
                counts[source] += len(result.cards)
                progressed = True
            cursors[source] = result.next_cursor
            if cursors[source] is None and not result.cards:
                continue
        if sum(counts.values()) >= 100:
            break
        if not progressed:
            break
    coverage = index.coverage().model_dump(mode="json")
    cards = []
    with index.database.connection() as db:
        rows = db.execute("SELECT data FROM card_sources ORDER BY card_id, url_key").fetchall()
    seen = set()
    for (raw,) in rows:
        from services.contracts import IdeaCard
        card = IdeaCard.model_validate_json(raw)
        if card.id not in seen:
            cards.append(card.model_dump(mode="json"))
            seen.add(card.id)
    output = Path("var/review-draft-cards.jsonl")
    output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in cards), encoding="utf-8")
    report = {
        "purpose": "private review-draft source sample; not an approved corpus",
        "index": str(index_path), "cards_file": str(output), "source_cards_received": counts,
        "coverage": coverage, "failures": failures,
    }
    Path("var/review-draft-collection-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
