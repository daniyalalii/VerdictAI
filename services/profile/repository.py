"""Transactional persistence for the initial validation workflow."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from importlib import import_module
from pathlib import Path
from typing import Any

from services.contracts import Profile, ProfileFields, TraceRecord, VerdictResult, now

MIGRATIONS = Path(__file__).with_name("migrations")


class Database:
    def __init__(self, location: str):
        self.location = location
        self.postgres = location.startswith(("postgresql://", "postgres://"))

    @contextmanager
    def connection(self) -> Iterator[Any]:
        if self.postgres:
            driver = import_module("psycopg")
            connection = driver.connect(self.location, connect_timeout=5)
        else:
            Path(self.location).parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.location, timeout=5)
            connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def execute(self, connection: Any, query: str, params: tuple = ()) -> Any:
        statement = query.replace("?", "%s") if self.postgres else query
        return connection.execute(statement, params)

    def migrate(self) -> None:
        with self.connection() as connection:
            if self.postgres:
                connection.execute("SELECT pg_advisory_xact_lock(4032001)")
            else:
                connection.execute("BEGIN IMMEDIATE")
            connection.execute("CREATE TABLE IF NOT EXISTS migrations (name TEXT PRIMARY KEY)")
            for path in sorted(MIGRATIONS.glob("*.sql")):
                applied = self.execute(connection, "SELECT 1 FROM migrations WHERE name = ?", (path.name,))
                if applied.fetchone():
                    continue
                for statement in path.read_text(encoding="utf-8").split(";"):
                    if statement.strip():
                        connection.execute(statement)
                self.execute(connection, "INSERT INTO migrations(name) VALUES (?)", (path.name,))

    def create_user(self, user_id: str, email: str, password_hash: str) -> bool:
        with self.connection() as connection:
            return self.execute(
                connection, """
                INSERT INTO users(id, email, hash, created_at)
                VALUES (?, ?, ?, ?) ON CONFLICT(email) DO NOTHING
                """, (user_id, email, password_hash, now().isoformat()),
            ).rowcount == 1

    def credentials(self, email: str) -> tuple[str, str] | None:
        with self.connection() as connection:
            row = self.execute(connection, "SELECT id, hash FROM users WHERE email = ?", (email,)).fetchone()
        return (row[0], row[1]) if row else None

    def create_session(self, token_hash: str, user_id: str, expires: datetime) -> None:
        with self.connection() as connection:
            self.execute(connection, "DELETE FROM sessions WHERE expires_at <= ?", (now().isoformat(),))
            self.execute(connection, "INSERT INTO sessions VALUES (?, ?, ?)", (token_hash, user_id, expires.isoformat()))

    def session_owner(self, token_hash: str) -> str | None:
        with self.connection() as connection:
            row = self.execute(
                connection, "SELECT user_id FROM sessions WHERE token_hash = ? AND expires_at > ?",
                (token_hash, now().isoformat()),
            ).fetchone()
        return str(row[0]) if row else None

    def profile(self, user_id: str) -> Profile | None:
        with self.connection() as connection:
            row = self.execute(
                connection, "SELECT version, data FROM profiles WHERE user_id = ?", (user_id,),
            ).fetchone()
        return Profile(user_id=user_id, version=row[0], **json.loads(row[1])) if row else None

    def update_profile(self, user_id: str, fields: ProfileFields) -> Profile:
        with self.connection() as connection:
            row = self.execute(connection, """
                INSERT INTO profiles(user_id, version, data) VALUES (?, 1, ?)
                ON CONFLICT(user_id) DO UPDATE SET version = profiles.version + 1, data = excluded.data
                RETURNING version
                """, (user_id, fields.model_dump_json())).fetchone()
            return Profile(user_id=user_id, version=row[0], **fields.model_dump())

    def create_run(self, run_id: str, idea_id: str, profile: Profile, title: str, description: str) -> None:
        created = now().isoformat()
        with self.connection() as connection:
            self.execute(connection, "INSERT INTO ideas VALUES (?, ?, ?, 'own')", (idea_id, profile.user_id, title))
            self.execute(
                connection, "INSERT INTO idea_versions VALUES (?, 1, ?, ?, ?)",
                (idea_id, description, profile.model_dump_json(), created),
            )
            self.execute(connection, "INSERT INTO runs VALUES (?, ?, 1, 'queued', ?)", (run_id, idea_id, created))

    def claim_run(self, run_id: str) -> bool:
        with self.connection() as connection:
            return self.execute(connection, """
                UPDATE runs SET status = 'running' WHERE id = ? AND status = 'queued'
                """, (run_id,)).rowcount == 1

    def store_verdict(self, verdict: VerdictResult) -> None:
        with self.connection() as connection:
            self.execute(connection, "INSERT INTO verdicts VALUES (?, ?, ?, ?, ?, ?, ?)", (
                verdict.run_id, verdict.idea_id, verdict.version, verdict.verdict.value,
                verdict.score, verdict.confidence, verdict.model_dump_json(),
            ))
            for entry in verdict.scores:
                self.execute(connection, "INSERT INTO dimension_scores VALUES (?, ?, ?, ?, ?)", (
                    verdict.run_id, entry.dimension.value, entry.score, entry.confidence,
                    json.dumps(entry.evidence_ids),
                ))
            self.execute(connection, "UPDATE runs SET status = 'completed' WHERE id = ?", (verdict.run_id,))

    def fail_run(self, run_id: str) -> None:
        with self.connection() as connection:
            self.execute(connection, "UPDATE runs SET status = 'failed' WHERE id = ? AND status = 'running'", (run_id,))

    def add_trace(self, record: TraceRecord) -> None:
        with self.connection() as connection:
            self.execute(connection, "INSERT INTO traces_index VALUES (?, ?, ?, ?, ?)", (
                record.run_id, record.step_id, record.cost_usd, record.latency_ms, record.model_dump_json(),
            ))

    def trace(self, run_id: str, after: int) -> list[TraceRecord]:
        with self.connection() as connection:
            rows = self.execute(connection, """
                SELECT data FROM traces_index WHERE run_id = ? AND step_id > ? ORDER BY step_id
                """, (run_id, after)).fetchall()
        return [TraceRecord.model_validate_json(row[0]) for row in rows]

    def run(self, user_id: str, run_id: str) -> dict[str, Any] | None:
        with self.connection() as connection:
            row = self.execute(connection, """
                SELECT r.id, r.idea_id, r.version, r.status, v.data FROM runs r
                JOIN ideas i ON r.idea_id = i.id LEFT JOIN verdicts v ON r.id = v.run_id
                WHERE i.user_id = ? AND r.id = ?
                """, (user_id, run_id)).fetchone()
        if not row:
            return None
        return {"run_id": row[0], "idea_id": row[1], "version": row[2], "status": row[3],
                "result": VerdictResult.model_validate_json(row[4]) if row[4] else None}

    def ideas(self, user_id: str) -> list[dict[str, str]]:
        with self.connection() as connection:
            rows = self.execute(connection, """
                SELECT i.id, i.title, i.source FROM ideas i
                WHERE i.user_id = ? ORDER BY (SELECT MAX(v.created_at) FROM idea_versions v WHERE v.idea_id = i.id) DESC
                """, (user_id,)).fetchall()
        return [{"idea_id": row[0], "title": row[1], "source": row[2]} for row in rows]

    def versions(self, user_id: str, idea_id: str) -> list[dict[str, Any]]:
        with self.connection() as connection:
            rows = self.execute(connection, """
                SELECT v.version, v.text, v.created_at, v.profile_snapshot, r.id, r.status, d.data
                FROM idea_versions v JOIN ideas i ON v.idea_id = i.id
                JOIN runs r ON r.idea_id = v.idea_id AND r.version = v.version
                LEFT JOIN verdicts d ON d.run_id = r.id
                WHERE i.user_id = ? AND i.id = ? ORDER BY v.version DESC
                """, (user_id, idea_id)).fetchall()
        return [{
            "version": row[0], "text": row[1], "created_at": row[2],
            "profile": Profile.model_validate_json(row[3]), "run_id": row[4], "status": row[5],
            "result": VerdictResult.model_validate_json(row[6]) if row[6] else None,
        } for row in rows]
