"""Collect one controlled page per source, advance cursors and import the cards."""

import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from services.http_client import post_json
from services.kb.index import Index
from services.scout_contracts import FetchRequest, FetchResult, Source

SOURCES: tuple[Source, ...] = ("hackernews", "github", "producthunt")


def collect(
    scout_url: str, path: str | Path, cursor_file: Path, niche: str, ops: str | None = None,
    *, sources: tuple[Source, ...] = SOURCES,
) -> dict:
    cursors = json.loads(cursor_file.read_text(encoding="utf-8")) if cursor_file.exists() else {}
    requests = [FetchRequest(source=source, niche=niche, cursor=cursors.get(f"{source}:{niche}"))
                for source in sources]
    request = json.dumps({"requests": [item.model_dump(mode="json") for item in requests]})
    results = [FetchResult.model_validate(item)
               for item in json.loads(post_json(scout_url.rstrip("/") + "/scout", request, 45))]
    if sorted(row.source for row in results) != sorted(sources):
        raise ValueError("Scout did not return one result per requested source")
    succeeded = [row for row in results if row.error is None]
    for row in succeeded:
        if any(card.source != row.source for card in row.cards):
            raise ValueError(f"Scout returned a card with the wrong source for {row.source}")
    report: dict = {
        "status": "complete" if len(succeeded) == len(results) else "partial" if succeeded else "failed",
        "niche": niche,
        "sources": [{"source": row.source, "received": len(row.cards), "blocked": row.blocked,
                     "error": row.error} for row in results],
    }
    if not succeeded:
        return report

    index = Index(path)
    index.initialize()
    imported = index.ingest([card for result in succeeded for card in result.cards])
    report["import"] = imported.model_dump(mode="json")
    for result in succeeded:
        cursors[f"{result.source}:{niche}"] = result.next_cursor
    cursor_file.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=cursor_file.parent, delete=False) as file:
        json.dump(cursors, file)
    os.replace(file.name, cursor_file)
    if ops:
        report["drift"] = json.loads(post_json(
            ops.rstrip("/") + "/drift", imported.coverage.model_dump_json(exclude={"index_version"}), 10,
        ))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scout", default="http://scouts:8000")
    parser.add_argument("--index", default=os.environ.get("VERDICT_KB_DATABASE") or "var/kb.sqlite3")
    parser.add_argument("--cursors", type=Path, default=Path("var/scout-cursors.json"))
    parser.add_argument("--niche", default="devtools")
    parser.add_argument("--source", choices=SOURCES, action="append", help="Collect only this source. May be repeated.")
    parser.add_argument("--agentops")
    args = parser.parse_args()
    sources = tuple(dict.fromkeys(args.source)) if args.source else SOURCES
    report = collect(args.scout, args.index, args.cursors, args.niche, args.agentops, sources=sources)
    print(json.dumps(report, indent=2))
    raise SystemExit(1 if report["status"] == "failed" else 0)
