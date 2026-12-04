from fastapi.testclient import TestClient

from services.agentops.main import create_app
from services.agentops.replay import replay
from services.contracts import Goal, Profile, TraceRecord
from services.orchestrator.replay import replay_case
from services.orchestrator.validation import recording
from services.verdict.engine import load_rules, with_what_if


def test_redacted_recording_replays_historical_case(tmp_path):
    profile = Profile(
        user_id="private-user", skills=["Python"], hours_per_week=10, weeks_available=10,
        team_size=2, compute="laptop", goal=Goal.PORTFOLIO, interests=["private interest"],
    )
    raw = replay_case("example", "idea", profile)
    verdict = with_what_if(raw, load_rules(), [])
    record = recording(raw, [], verdict)
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/recording", json=record.model_dump(mode="json")).status_code == 201
        downloaded = client.get("/runs/example/recording")
        assert "private-user" not in downloaded.text and "private interest" not in downloaded.text
        assert replay(record.__class__.model_validate_json(downloaded.text))


def test_drift_uses_measured_counts_and_no_shift_until_baseline(tmp_path):
    coverage = {"cards": 20, "sources": {"github": 20}, "niches": {"education": 20}}
    with TestClient(create_app(tmp_path)) as client:
        for index, verdict in enumerate(["GO", "NO-GO"]):
            trace = TraceRecord(
                run_id=f"run-{index}", step_id=1, agent="verdict_engine", kind="decision", output={"verdict": verdict},
            )
            assert client.post("/trace", json=trace.model_dump(mode="json")).status_code == 201
            assert len(client.get(f"/runs/run-{index}/trace").json()) == 1
            report = client.post("/drift", json=coverage).json()
            assert report["verdict_count"] == index + 1
            if index == 0:
                assert report["distribution_total_variation"] is None
            else:
                assert report["distribution_total_variation"] == 0.5
