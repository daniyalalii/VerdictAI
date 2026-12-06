"""Transactional persistence for the initial validation workflow."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from importlib import import_module
from pathlib import Path
from typing import Any

from services.contracts import (
    Evidence,
    Profile,
    ProfileFields,
    TraceRecord,
    VerdictResult,
    now,
)
from services.discovery_contracts import Recommendation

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

    def create_run(
        self, run_id: str, idea_id: str, profile: Profile, title: str, description: str,
        estimated_hours: float | None = None, replay: bool = False, hosted: bool = False,
        source: str = "own", discovery: bool = False, niche: str | None = None,
        discover_parent: str | None = None, deep_search: bool = False,
    ) -> None:
        created = now().isoformat()
        with self.connection() as connection:
            self.execute(connection, "INSERT INTO ideas VALUES (?, ?, ?, ?)", (idea_id, profile.user_id, title, source))
            self.execute(
                connection, "INSERT INTO idea_versions VALUES (?, 1, ?, ?, ?)",
                (idea_id, description, profile.model_dump_json(), created),
            )
            self.execute(connection, "INSERT INTO runs VALUES (?, ?, 1, 'queued', ?)", (run_id, idea_id, created))
            self.execute(connection, """
                INSERT INTO run_workflow(
                    run_id, estimated_hours, replay, hosted_requested, discover_parent, deep_search_requested
                ) VALUES (?, ?, ?, ?, ?, ?)
                """, (run_id, estimated_hours, int(replay), int(hosted), discover_parent, int(deep_search)))
            if discovery:
                self.execute(connection, "INSERT INTO discoveries(run_id, niche) VALUES (?, ?)", (run_id, niche))

    def complete_discovery(self, run_id: str, recommendations: list[Recommendation], note: str) -> None:
        with self.connection() as connection:
            self.execute(connection, "UPDATE discoveries SET recommendations = ?, note = ? WHERE run_id = ?", (
                json.dumps([row.model_dump(mode="json") for row in recommendations]), note, run_id,
            ))
            self.execute(connection, "UPDATE runs SET status = 'completed' WHERE id = ?", (run_id,))

    def revision(
        self, user_id: str, idea_id: str, base_version: int, run_id: str, description: str,
        estimated_hours: float | None, review: dict | None = None,
    ) -> dict[str, Any] | None:
        with self.connection() as connection:
            owner = self.execute(connection, "UPDATE ideas SET title = title WHERE id = ? AND user_id = ? RETURNING title",
                                 (idea_id, user_id)).fetchone()
            if not owner:
                return None
            base = self.execute(connection, """
                SELECT v.version, v.profile_snapshot, r.id, r.status, d.data
                FROM idea_versions v
                JOIN runs r ON r.idea_id = v.idea_id AND r.version = v.version
                LEFT JOIN verdicts d ON d.run_id = r.id
                WHERE v.idea_id = ? ORDER BY v.version DESC LIMIT 1
                """, (idea_id,)).fetchone()
            if not base or base[0] != base_version or base[3] != "completed":
                return None
            version = base_version + 1
            created = now().isoformat()
            self.execute(connection, "INSERT INTO idea_versions VALUES (?, ?, ?, ?, ?)",
                         (idea_id, version, description, base[1], created))
            self.execute(connection, "INSERT INTO runs VALUES (?, ?, ?, 'queued', ?)",
                         (run_id, idea_id, version, created))
            self.execute(connection, """
                INSERT INTO run_workflow(run_id, estimated_hours, base_run_id, review) VALUES (?, ?, ?, ?)
                """, (run_id, estimated_hours, base[2], json.dumps(review) if review is not None else None))
            return {"version": version, "profile": Profile.model_validate_json(base[1]), "title": owner[0],
                    "base": VerdictResult.model_validate_json(base[4])}

    def workflow(self, run_id: str) -> dict[str, Any]:
        with self.connection() as connection:
            row = self.execute(connection, """
                SELECT w.estimated_hours, w.replay, w.hosted_requested, w.base_run_id,
                       w.review, w.evidence_snapshot, w.question, w.estimate_usd, hosted.decision,
                       w.deep_search_requested, deep.decision
                FROM run_workflow w
                LEFT JOIN approvals hosted ON hosted.run_id = w.run_id AND hosted.action = 'hosted_score'
                LEFT JOIN approvals deep ON deep.run_id = w.run_id AND deep.action = 'deep_search'
                WHERE w.run_id = ?
                """, (run_id,)).fetchone()
        if not row:
            return {}
        return {
            "estimated_hours": row[0], "replay": bool(row[1]), "hosted_requested": bool(row[2]), "base_run_id": row[3],
            "review": json.loads(row[4]) if row[4] else None,
            "evidence": [Evidence.model_validate(item) for item in json.loads(row[5])] if row[5] is not None else None,
            "question": row[6], "estimate_usd": row[7], "approval": row[8],
            "deep_search_requested": bool(row[9]), "deep_search_approval": row[10],
        }

    def pause(
        self, run_id: str, records: list[Evidence], *, question: str | None = None,
        estimate: float | None = None, action: str | None = None, estimate_requests: int | None = None,
    ) -> None:
        snapshot = json.dumps([item.model_dump(mode="json") for item in records])
        with self.connection() as connection:
            self.execute(connection, """
                UPDATE run_workflow SET evidence_snapshot = ?, question = ?, estimate_usd = ?,
                    pending_action = ?, estimate_requests = ? WHERE run_id = ?
                """, (snapshot, question, estimate, action, estimate_requests, run_id))
            self.execute(connection, "UPDATE runs SET status = 'queued' WHERE id = ? AND status = 'running'", (run_id,))

    def answer(self, run_id: str, estimated_hours: float) -> bool:
        with self.connection() as connection:
            return self.execute(connection, """
                UPDATE run_workflow SET estimated_hours = ?, question = NULL
                WHERE run_id = ? AND question IS NOT NULL
                """, (estimated_hours, run_id)).rowcount == 1

    def approve(self, run_id: str, action: str, decision: str) -> bool:
        with self.connection() as connection:
            row = self.execute(connection, """
                UPDATE run_workflow SET estimate_usd = NULL, pending_action = NULL, estimate_requests = NULL
                WHERE run_id = ? AND estimate_usd IS NOT NULL
                    AND COALESCE(pending_action, 'hosted_score') = ?
                RETURNING run_id
                """, (run_id, action)).fetchone()
            if row is None:
                return False
            self.execute(connection, "INSERT INTO approvals VALUES (?, ?, ?, ?)",
                         (run_id, action, decision, now().isoformat()))
            return True

    def claim_deep_search(self, run_id: str) -> bool:
        with self.connection() as connection:
            return self.execute(connection, """
                UPDATE run_workflow SET deep_search_started = 1
                WHERE run_id = ? AND deep_search_started = 0 AND EXISTS (
                    SELECT 1 FROM approvals WHERE run_id = ?
                        AND action = 'deep_search' AND decision = 'approve'
                )
                """, (run_id, run_id)).rowcount == 1

    def run_args(self, run_id: str) -> dict[str, Any]:
        with self.connection() as connection:
            row = self.execute(connection, """
                SELECT i.title, v.text, v.profile_snapshot, r.idea_id, r.version
                FROM runs r JOIN ideas i ON i.id = r.idea_id
                JOIN idea_versions v ON v.idea_id = r.idea_id AND v.version = r.version
                WHERE r.id = ?
                """, (run_id,)).fetchone()
        return {"title": row[0], "text": row[1], "profile": Profile.model_validate_json(row[2]),
                "idea_id": row[3], "version": row[4]}

    def claim_run(self, run_id: str) -> bool:
        with self.connection() as connection:
            claimed = self.execute(connection, """
                UPDATE runs SET status = 'running' WHERE id = ? AND status = 'queued'
                AND NOT EXISTS (SELECT 1 FROM run_workflow WHERE run_id = ? AND
                    (question IS NOT NULL OR estimate_usd IS NOT NULL))
                """, (run_id, run_id)).rowcount == 1
            if claimed:
                deadline = (now() + timedelta(minutes=10)).isoformat()
                self.execute(connection, "UPDATE run_workflow SET execution_deadline = ? WHERE run_id = ?",
                             (deadline, run_id))
            return claimed

    def pending_runs(self, limit: int = 8) -> list[tuple[str, bool, str | None]]:
        with self.connection() as connection:
            self.execute(connection, """
                UPDATE runs SET status = 'failed' WHERE status = 'running' AND id IN (
                    SELECT run_id FROM run_workflow WHERE execution_deadline <= ?
                )
                """, (now().isoformat(),))
            self.execute(connection, """
                UPDATE runs SET status = 'failed' WHERE status = 'queued' AND id IN (
                    SELECT w.run_id FROM run_workflow w JOIN runs parent ON parent.id = w.discover_parent
                    WHERE parent.status = 'failed'
                )
                """)
            rows = self.execute(connection, """
                SELECT r.id, d.run_id, d.niche FROM runs r
                JOIN run_workflow w ON w.run_id = r.id LEFT JOIN discoveries d ON d.run_id = r.id
                WHERE r.status = 'queued' AND w.question IS NULL AND w.estimate_usd IS NULL
                    AND w.discover_parent IS NULL
                ORDER BY r.created_at LIMIT ?
                """, (limit,)).fetchall()
        return [(row[0], row[1] is not None, row[2]) for row in rows]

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

    def metrics(self, user_id: str) -> dict:
        with self.connection() as connection:
            rows = self.execute(connection, """
                SELECT t.data FROM traces_index t
                JOIN runs r ON t.run_id = r.id JOIN ideas i ON r.idea_id = i.id
                WHERE i.user_id = ? ORDER BY r.created_at DESC, t.step_id DESC LIMIT 2000
                """, (user_id,)).fetchall()
            approvals = self.execute(connection, """
                SELECT a.decision, COUNT(*) FROM approvals a
                JOIN runs r ON a.run_id = r.id JOIN ideas i ON r.idea_id = i.id
                WHERE i.user_id = ? GROUP BY a.decision
                """, (user_id,)).fetchall()
        records = [TraceRecord.model_validate_json(row[0]) for row in rows]
        spend: dict[str, float] = {}
        verdict_counts: dict[str, int] = {}
        timings: dict[str, list[float]] = {}
        for trace in records:
            spend[trace.run_id] = spend.get(trace.run_id, 0.0) + trace.cost_usd
            timings.setdefault(trace.agent, []).append(trace.latency_ms)
            value = trace.output.get("verdict")
            if trace.agent == "verdict_engine" and isinstance(value, str):
                verdict_counts[value] = verdict_counts.get(value, 0) + 1
        total = sum(spend.values())
        lookup = [trace for trace in records if trace.tool in ("search_kb", "reuse_search") or trace.agent == "verdict_engine"]
        return {
            "sample_size": len(records), "spend_usd": total,
            "cost_per_verdict_usd": total / sum(verdict_counts.values()) if verdict_counts else 0,
            "verdicts": verdict_counts, "average_latency_ms": {
                agent: sum(samples) / len(samples) for agent, samples in timings.items()
            },
            "cache_hit_rate": sum(trace.cache_hit for trace in lookup) / len(lookup) if lookup else 0,
            "fallbacks": sum(trace.output.get("fallback") is True for trace in records),
            "blocked_injections": sum(int(trace.output.get("blocked_injections") or 0) for trace in records),
            "approvals": dict(approvals),
        }

    def run(self, user_id: str, run_id: str) -> dict[str, Any] | None:
        with self.connection() as connection:
            row = self.execute(connection, """
                SELECT r.id, r.idea_id, r.version, r.status, v.data, w.question, w.estimate_usd,
                       d.recommendations, d.note, w.pending_action, w.estimate_requests FROM runs r
                JOIN ideas i ON r.idea_id = i.id LEFT JOIN verdicts v ON r.id = v.run_id
                LEFT JOIN run_workflow w ON w.run_id = r.id
                LEFT JOIN discoveries d ON d.run_id = r.id
                WHERE i.user_id = ? AND r.id = ?
                """, (user_id, run_id)).fetchone()
        if not row:
            return None
        status = "awaiting_answer" if row[5] else ("awaiting_approval" if row[6] is not None else row[3])
        return {"run_id": row[0], "idea_id": row[1], "version": row[2], "status": status,
                "question": row[5], "estimate_usd": row[6],
                "approval_action": (row[9] or "hosted_score") if row[6] is not None else None,
                "estimate_requests": row[10],
                "recommendations": json.loads(row[7]) if row[7] is not None else None, "note": row[8],
                "result": VerdictResult.model_validate_json(row[4]) if row[4] else None}

    def ideas(self, user_id: str) -> list[dict[str, str]]:
        with self.connection() as connection:
            rows = self.execute(connection, """
                SELECT i.id, i.title, i.source FROM ideas i
                WHERE i.user_id = ? AND NOT EXISTS (
                    SELECT 1 FROM runs r JOIN discoveries d ON d.run_id = r.id WHERE r.idea_id = i.id
                )
                ORDER BY (SELECT MAX(v.created_at) FROM idea_versions v WHERE v.idea_id = i.id) DESC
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
