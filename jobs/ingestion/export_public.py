"""Export the public evidence tables, never the account or workflow tables."""

import argparse
import json
import os
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory

from jobs.ingestion.migrate_legacy import copy_index_rows
from services.contracts import IdeaCard
from services.kb.index import INDEX_VERSION, Index


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def export_snapshot(source: Index, destination: Path, require_course_coverage: bool = False) -> dict:
    if destination.exists():
        raise ValueError("Choose a new snapshot directory")
    if not source.database.postgres and not Path(source.database.location).is_file():
        raise ValueError("The source SQLite evidence index does not exist")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".evidence-export-") as staged:
        workspace = Path(staged)
        sqlite_path = workspace / "evidence.sqlite3"
        snapshot = Index(sqlite_path)
        with source.database.connection() as connection:
            if source.database.postgres:
                connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            else:
                connection.execute("BEGIN")
            revision = connection.execute("SELECT revision FROM index_metadata WHERE id = 1").fetchone()[0]
            counts = copy_index_rows(connection, snapshot)

        coverage = snapshot.coverage()
        qualifies = coverage.cards >= 1500 and len(coverage.sources) >= 3
        if require_course_coverage and not qualifies:
            raise ValueError("A course snapshot needs at least 1,500 deduplicated cards and three sources")

        cards_path = workspace / "cards.jsonl"
        with snapshot.database.connection() as connection, cards_path.open("w", encoding="utf-8", newline="\n") as stream:
            for (record,) in connection.execute("SELECT data FROM card_sources ORDER BY card_id, url_key"):
                card = IdeaCard.model_validate_json(record)
                stream.write(card.model_dump_json() + "\n")
        report = {
            "source_revision": f"{INDEX_VERSION}:{'postgres' if source.database.postgres else 'sqlite'}:{revision}",
            "coverage": coverage.model_dump(mode="json"),
            "records": counts,
            "meets_course_coverage": qualifies,
            "sha256": {path.name: checksum(path) for path in (sqlite_path, cards_path)},
        }
        (workspace / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        destination.mkdir()
        for name in ("evidence.sqlite3", "cards.jsonl", "manifest.json"):
            (workspace / name).rename(destination / name)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--index", default=os.environ.get("VERDICT_KB_DATABASE") or "var/kb.sqlite3")
    parser.add_argument("--require-course-coverage", action="store_true")
    args = parser.parse_args()
    try:
        manifest = export_snapshot(Index(args.index), args.destination, args.require_course_coverage)
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
