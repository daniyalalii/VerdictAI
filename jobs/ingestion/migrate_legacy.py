"""Copy a legacy SQLite index into an empty target, preserving citation IDs."""

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from services.kb.index import Index

TABLES = (
    ("cards", "id, fingerprint", "?, ?"),
    ("card_sources", "url_key, card_id, data", "?, ?, ?"),
    ("chunks", "id, url_key, quote, tokens, vector", "?, ?, ?, ?, ?"),
)


def copy_index_rows(old: Any, target: Index) -> dict[str, int]:
    """Copy only the evidence tables from an already-open source snapshot."""
    target.initialize()
    counts = {}
    with target.database.connection() as new:
        target.lock_writes(new)
        if new.execute("SELECT 1 FROM cards LIMIT 1").fetchone():
            raise ValueError("Target evidence store already contains cards")
        for name, columns, placeholders in TABLES:
            rows = old.execute(f"SELECT {columns} FROM {name} ORDER BY 1")
            statement = f"INSERT INTO {name} ({columns}) VALUES ({placeholders})"
            counts[name] = 0
            for row in rows:
                target.database.execute(new, statement, row)
                counts[name] += 1
        revision = old.execute("SELECT revision FROM index_metadata WHERE id = 1").fetchone()[0]
        target.database.execute(
            new, "UPDATE index_metadata SET revision = ? WHERE id = 1", (revision + 1,),
        )
    return counts


def copy_snapshot(source: Path, target: Index) -> dict[str, int]:
    if not source.is_file():
        raise ValueError("Legacy index file does not exist")
    if not target.database.postgres and Path(target.database.location).resolve() == source.resolve():
        raise ValueError("Choose a separate database for the migrated index")

    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as old:
        old.execute("BEGIN")
        return copy_index_rows(old, target)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sqlite_index", type=Path)
    arguments = parser.parse_args()
    target = os.environ.get("VERDICT_KB_DATABASE")
    if not target or not target.startswith(("postgresql://", "postgres://")):
        parser.error("Set VERDICT_KB_DATABASE to an empty PostgreSQL evidence store")
    counts = copy_snapshot(arguments.sqlite_index, Index(target))
    print(f"Copied {counts['cards']} cards, {counts['card_sources']} source rows and {counts['chunks']} vectors.")


if __name__ == "__main__":
    main()
