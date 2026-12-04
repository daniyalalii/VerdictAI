import json
import os
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi import Path as RoutePath
from pydantic import Field

from services.contracts import Contract, TraceRecord, Verdict, now
from services.replay_contracts import RecordedRun

RunID = Annotated[str, RoutePath(pattern=r"^[a-zA-Z0-9_-]{1,80}$")]


class IngestionCoverage(Contract):
    cards: int = Field(ge=0)
    sources: dict[str, int]
    niches: dict[str, int]
    last_fetched: str | None = None


def valid_run_id(run_id: str) -> bool:
    return 0 < len(run_id) <= 80 and run_id.isascii() and run_id.replace("-", "").replace("_", "").isalnum()


def create_app(root: Path) -> FastAPI:
    app = FastAPI(title="VerdictAI AgenticOps")
    writer = Lock()

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> dict[str, str]:
        root.mkdir(parents=True, exist_ok=True)
        return {"status": "ok"}

    @app.post("/trace", status_code=201)
    def store(trace: TraceRecord) -> dict[str, int]:
        if not valid_run_id(trace.run_id):
            raise HTTPException(422, "Invalid run ID")
        with writer:
            root.mkdir(parents=True, exist_ok=True)
            with (root / f"{trace.run_id}.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(trace.model_dump_json() + "\n")
        return {"step_id": trace.step_id}

    @app.post("/recording", status_code=201)
    def record(run: RecordedRun) -> dict[str, str]:
        if not valid_run_id(run.case.run_id):
            raise HTTPException(422, "Invalid run ID")
        with writer:
            root.mkdir(parents=True, exist_ok=True)
            (root / f"{run.case.run_id}.replay.json").write_text(run.model_dump_json(), encoding="utf-8")
        return {"run_id": run.case.run_id}

    @app.get("/runs/{run_id}/recording")
    def read_recording(run_id: RunID) -> RecordedRun:
        path = root / f"{run_id}.replay.json"
        with writer:
            if not path.exists():
                raise HTTPException(404, "Recording unavailable")
            return RecordedRun.model_validate_json(path.read_text(encoding="utf-8"))

    @app.get("/runs/{run_id}/trace")
    def read(run_id: RunID) -> list[TraceRecord]:
        file = root / f"{run_id}.jsonl"
        with writer:
            if not file.exists():
                return []
            return [TraceRecord.model_validate_json(line) for line in file.read_text(encoding="utf-8").splitlines()]

    @app.post("/drift")
    def drift(coverage: IngestionCoverage) -> dict:
        root.mkdir(parents=True, exist_ok=True)
        file = root / "drift.json"
        with writer:
            prior = json.loads(file.read_text(encoding="utf-8")) if file.exists() else None
            counts: Counter[str] = Counter()
            trace_files = sorted(root.glob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True)[:500]
            for path in trace_files:
                for line in path.read_text(encoding="utf-8").splitlines():
                    trace = TraceRecord.model_validate_json(line)
                    verdict = trace.output.get("verdict")
                    if trace.agent == "verdict_engine" and isinstance(verdict, str):
                        counts[verdict] += 1
            total = sum(counts.values())
            distribution = {label.value: counts[label.value] / total if total else 0.0 for label in Verdict}
            shift = None
            if prior and prior["verdict_count"] and total:
                shift = sum(abs(rate - prior["verdict_distribution"].get(label, 0))
                            for label, rate in distribution.items()) / 2
            report = {
                "observed_at": now().isoformat(), "coverage": coverage.model_dump(), "verdict_count": total,
                "verdict_distribution": distribution, "distribution_total_variation": shift,
            }
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=root, delete=False) as temporary:
                json.dump(report, temporary)
            os.replace(temporary.name, file)
        return report

    return app


app = create_app(Path(os.environ.get("VERDICT_TRACE_PATH", "var/traces")))
