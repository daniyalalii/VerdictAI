import pytest
from fastapi.testclient import TestClient

from services.gateway.main import create_app

PROFILE = {
    "skills": ["Python"], "hours_per_week": 5, "weeks_available": 8,
    "team_size": 1, "compute": "laptop", "goal": "course_project", "interests": ["Education"],
}
IDEA = {
    "title": "Classroom planner", "description": "Help students organize their course deadlines.",
    "estimated_hours": 20,
}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(str(tmp_path / "state.sqlite3"))) as client:
        yield client


def account(client, email):
    credentials = {"email": email, "password": "a testing passphrase"}
    assert client.post("/auth/register", json=credentials).status_code == 201
    reply = client.post("/auth/login", json=credentials)
    assert reply.status_code == 200
    return {"Authorization": "Bearer " + reply.json()["access_token"]}


def test_profile_to_verdict_history_and_comparison(client):
    headers = account(client, "student@example.com")
    assert client.get("/").status_code == 200
    assert client.get("/profile", headers=headers).json() is None
    assert client.post("/validate", json=IDEA, headers=headers).status_code == 409
    assert client.put("/profile", json=PROFILE, headers=headers).json()["version"] == 1
    started = client.post("/validate", json=IDEA, headers=headers)
    assert started.status_code == 202
    run = started.json()
    status = client.get(f"/runs/{run['run_id']}", headers=headers).json()
    assert status["status"] == "completed"
    assert status["result"]["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert status["result"]["gates"]["evidence"] == "fail"
    assert all(score["score"] is None for score in status["result"]["scores"])
    events = client.get(f"/runs/{run['run_id']}/events", headers=headers)
    assert events.text.count("event: trace") == 3
    assert "event: done" in events.text
    assert IDEA["description"] not in events.text
    assert client.put("/profile", json={**PROFILE, "hours_per_week": 10}, headers=headers).json()["version"] == 2
    history = client.get("/ideas", headers=headers).json()
    assert history[0]["idea_id"] == run["idea_id"]
    version = client.get(f"/ideas/{run['idea_id']}/versions", headers=headers).json()[0]
    assert version["profile"]["version"] == 1 and version["profile"]["hours_per_week"] == 5
    second = client.post("/validate", json={**IDEA, "title": "Another idea"}, headers=headers).json()
    reply = client.get("/compare", params={"left": run["run_id"], "right": second["run_id"]}, headers=headers)
    assert reply.status_code == 200
    assert len(reply.json()["left"]["scores"]) == len(reply.json()["right"]["scores"]) == 6


def test_run_and_idea_access_is_private(client):
    first = account(client, "student@example.com")
    second = account(client, "other@example.com")
    client.put("/profile", json=PROFILE, headers=first)
    run = client.post("/validate", json=IDEA, headers=first).json()
    paths = [
        f"/runs/{run['run_id']}", f"/runs/{run['run_id']}/events",
        f"/ideas/{run['idea_id']}/versions",
        f"/compare?left={run['run_id']}&right={run['run_id']}",
    ]
    for path in paths:
        assert client.get(path, headers=second).status_code == 404
        assert client.get(path).status_code == 401


def test_invalid_registration_does_not_echo_input(client):
    reply = client.post("/auth/register", json={"email": "invalid", "password": "private"})
    assert reply.status_code == 422
    assert "private" not in reply.text


def test_same_recorded_idea_changes_with_saved_profile(client, tmp_path):
    with TestClient(create_app(str(tmp_path / "replay.sqlite3"), replay_enabled=True)) as replay:
        headers = account(replay, "student@example.com")
        profile = {**PROFILE, "goal": "portfolio", "hours_per_week": 10, "weeks_available": 10}
        for team_size, expected in [(2, "GO"), (1, "NO-GO")]:
            replay.put("/profile", json={**profile, "team_size": team_size}, headers=headers)
            run = replay.post("/demo/replay", headers=headers)
            assert run.status_code == 202
            result = replay.get(f"/runs/{run.json()['run_id']}", headers=headers).json()["result"]
            assert result["verdict"] == expected
            assert result["scores"][0]["model"] == "fixture@v1"
    headers = account(client, "no-replay@example.com")
    assert client.post("/demo/replay", headers=headers).status_code == 404
