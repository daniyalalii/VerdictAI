import pytest
from fastapi.testclient import TestClient

from services.contracts import Evidence
from services.gateway import main as gateway
from services.gateway.main import create_app
from services.orchestrator.discovery import Discovery, analyst_client, ideation_client
from services.orchestrator.main import create_app as create_worker
from services.orchestrator.validation import (
    Validation,
    knowledge_client,
    scoring_client,
    verdict_client,
    what_if_client,
)
from services.profile import client as profile_client
from services.profile.repository import Database
from services.scorer.service import ScoringService
from services.scoring_contracts import Completion
from services.validators.agents import run_agents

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


def test_gateway_allows_time_for_password_checks_without_retrying(tmp_path, monkeypatch):
    attempts = []

    def profile_response(url, body, timeout):
        path = url.removeprefix("http://profile")
        attempts.append(path)
        if path == "/session":
            assert timeout == 3
            return '{"user_id":null}'
        if timeout < 4:
            raise TimeoutError
        return {"/register": '{"registered":true}', "/login": '{"token":"test-token"}'}[path]

    monkeypatch.setattr(profile_client, "post_json", profile_response)
    with TestClient(create_app(str(tmp_path / "state.sqlite3"), profile_url="http://profile")) as client:
        headers = account(client, "student@example.com")
        assert headers == {"Authorization": "Bearer test-token"}
        assert client.get("/profile", headers=headers).status_code == 401
    assert attempts == ["/register", "/login", "/session"]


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


@pytest.fixture
def configured_workflow(monkeypatch, tmp_path):
    records = [
        Evidence.model_validate({
            "evidence_id": f"fixture-{index}", "card_id": f"fixture-{index}",
            "quote": "Students have reported that lab reservations are lost when calendars fail.",
            "source": source, "url": f"https://example.test/study/{index}",
        })
        for index, source in enumerate(("hackernews", "github", "hackernews"))
    ]
    searches = []
    scored = []

    def search(query):
        searches.append(query)
        return records

    def score(batch):
        scored.append(batch)
        service = ScoringService(lambda messages: Completion(
            model="fixture-scorer", tokens_in=10, tokens_out=5, text=(
                '{"score":4.0,"confidence":0.8,"evidence_ids":["fixture-0"],'
                '"reason":"Students have reported that lab reservations are lost"}'
            ),
        ), None)
        return run_agents(batch, service.score)

    monkeypatch.setattr(gateway, "knowledge_client", lambda _: search)
    monkeypatch.setattr(gateway, "scoring_client", lambda _: score)
    with TestClient(create_app(str(tmp_path / "workflow.sqlite3"), replay_enabled=True, hosted_enabled=True)) as app:
        headers = account(app, "workflow@example.test")
        app.put("/profile", json={**PROFILE, "goal": "portfolio", "hours_per_week": 10,
                                  "weeks_available": 10, "team_size": 2}, headers=headers)
        yield app, headers, searches, scored


@pytest.mark.parametrize("decision", ["approve", "decline"])
def test_clarification_and_approval_resume_once(configured_workflow, decision):
    app, headers, searches, scored = configured_workflow
    run = app.post("/validate", headers=headers, json={
        **IDEA, "estimated_hours": None, "request_hosted": True,
    }).json()
    path = "/runs/" + run["run_id"]
    assert app.get(path, headers=headers).json()["status"] == "awaiting_answer"
    assert not scored
    assert app.post(path + "/answer", headers=headers, json={"estimated_hours": 60}).status_code == 202
    waiting = app.get(path, headers=headers).json()
    assert waiting["status"] == "awaiting_approval" and waiting["estimate_usd"] == 0.50
    assert not scored
    assert app.post(path + "/approve", headers=headers, json={"decision": decision}).status_code == 202
    assert app.post(path + "/approve", headers=headers, json={"decision": decision}).status_code == 409
    final = app.get(path, headers=headers).json()
    assert final["status"] == "completed" and final["result"]["verdict"] == "GO"
    assert len(scored) == len(searches) == 1
    assert scored[0].allow_hosted is (decision == "approve")
    assert app.get(path + "/events", headers=headers).text.count("event: trace") >= 9


def test_challenge_removal_and_what_if_save_new_verdicts(configured_workflow):
    app, headers, _, scored = configured_workflow
    first = app.post("/demo/replay", headers=headers).json()
    claim = app.post(f"/ideas/{first['idea_id']}/challenge", headers=headers,
                     json={"version": 1, "dimension": "competition"}).json()
    assert claim["supported"] is False
    revised = app.get("/runs/" + claim["revision"]["run_id"], headers=headers).json()
    assert revised["result"]["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert revised["result"]["version"] == 2
    assert app.get("/runs/" + first["run_id"], headers=headers).json()["result"]["verdict"] == "GO"

    second = app.post("/demo/replay", headers=headers).json()
    proposal = app.post(f"/ideas/{second['idea_id']}/whatif", headers=headers, json={"version": 1})
    assert proposal.status_code == 202
    revised = app.get("/runs/" + proposal.json()["run_id"], headers=headers).json()
    assert revised["result"]["version"] == 2
    assert revised["result"]["score"] == 80
    assert "Scope change" in scored[0].idea
    check = app.post(f"/ideas/{second['idea_id']}/challenge", headers=headers,
                     json={"version": 2, "dimension": "demand_pain"}).json()
    assert check["supported"] is True


def test_discover_ranks_validated_proposals_and_saves_child_runs(configured_workflow):
    app, headers, _, scored = configured_workflow
    started = app.post("/discover", headers=headers, json={"niche": "education"})
    assert started.status_code == 202
    status = app.get("/runs/" + started.json()["run_id"], headers=headers).json()
    assert status["status"] == "completed"
    recommendations = status["recommendations"]
    assert 1 <= len(recommendations) <= 3
    assert len(scored) == len(recommendations)
    for row in recommendations:
        assert row["verdict"] == "GO" and row["gap"]["evidence_id"].startswith("fixture-")
        assert app.get("/runs/" + row["run_id"], headers=headers).json()["result"]["score"] == 80
    history = app.get("/ideas", headers=headers).json()
    assert history and all(row["title"] != "Discover" for row in history)


def test_standalone_worker_consumes_durable_gateway_queue(tmp_path):
    path = str(tmp_path / "worker.sqlite3")
    database = Database(path)
    validation = Validation(database, verdict_client(None), knowledge_client(None), scoring_client(None),
                            what_if_client(None))
    discovery = Discovery(database, validation, analyst_client(None), ideation_client(None))
    with TestClient(create_app(path, external_worker=True)) as app:
        headers = account(app, "queue@example.test")
        app.put("/profile", json=PROFILE, headers=headers)
        run = app.post("/validate", json=IDEA, headers=headers).json()
        run_path = "/runs/" + run["run_id"]
        assert app.get(run_path, headers=headers).json()["status"] == "queued"
        with TestClient(create_worker(database, validation, discovery)) as worker:
            assert worker.get("/ready").status_code == 200
            assert "event: done" in app.get(run_path + "/events", headers=headers).text
        assert app.get(run_path, headers=headers).json()["result"]["verdict"] == "INSUFFICIENT_EVIDENCE"


def test_discover_does_not_validate_a_defeated_proposal(monkeypatch, tmp_path):
    quotes = [
        "Teachers need offline attendance and timestamp exports.",
        "Classroom Scheduler already supports offline attendance and timestamp exports unconditionally.",
    ]
    records = [
        Evidence.model_validate({
            "evidence_id": f"record-{index}", "card_id": f"card-{index}", "quote": quote,
            "source": "github", "url": f"https://example.test/independent/{index}", "niche_tags": ["education"],
        })
        for index, quote in enumerate(quotes)
    ]
    monkeypatch.setattr(gateway, "knowledge_client", lambda _: lambda query: records)
    with TestClient(create_app(str(tmp_path / "discover.sqlite3"))) as app:
        headers = account(app, "debate@example.test")
        assert app.put("/profile", headers=headers, json=PROFILE).status_code == 200
        started = app.post("/discover", headers=headers, json={"niche": "education"}).json()
        path = "/runs/" + started["run_id"]
        result = app.get(path, headers=headers).json()
        assert result["status"] == "completed" and result["recommendations"] == []
        trace = app.get(path + "/trace", headers=headers).json()
        assert any(row["output"].get("disposition") == "defeated" and
                   row["output"].get("gap_evidence_id") == "record-0" and
                   row["output"].get("evidence_id") == "record-1" for row in trace)
        assert not any(row["agent"] == "validate_proposal" for row in trace)


@pytest.mark.parametrize("decision", ["approve", "decline"])
def test_deep_search_requires_its_own_approval(monkeypatch, tmp_path, decision):
    scout_calls = []
    search_calls = []
    refreshed = [
        Evidence.model_validate({
            "evidence_id": f"deep-{index}", "card_id": f"deep-{index}",
            "quote": "Students described recurring double bookings of laboratory equipment.",
            "source": source, "url": f"https://example.test/deep/{index}",
        })
        for index, source in enumerate(("hackernews", "github", "hackernews"))
    ]

    def search(query):
        search_calls.append(query)
        return refreshed if scout_calls else []

    def scout(topic):
        scout_calls.append(topic)
        return len(refreshed)

    monkeypatch.setattr(gateway, "knowledge_client", lambda _: search)
    monkeypatch.setattr(gateway, "scout_client", lambda _scout, _kb: scout)
    with TestClient(create_app(
        str(tmp_path / "deep.sqlite3"), hosted_enabled=True, deep_search_enabled=True,
    )) as app:
        headers = account(app, "deep-search@example.test")
        app.put("/profile", json=PROFILE, headers=headers)
        app.post("/validate", json=IDEA, headers=headers)
        assert not scout_calls

        started = app.post("/validate", json={
            **IDEA, "request_deep_search": True, "request_hosted": True,
        }, headers=headers).json()
        path = "/runs/" + started["run_id"]
        waiting = app.get(path, headers=headers).json()
        assert waiting["status"] == "awaiting_approval"
        assert waiting["approval_action"] == "deep_search"
        assert waiting["estimate_requests"] == 11 and waiting["estimate_usd"] == 0
        assert not scout_calls
        assert app.post(path + "/approve", json={"decision": "approve"}, headers=headers).status_code == 409

        approval = {"decision": decision, "action": "deep_search"}
        assert app.post(path + "/approve", json=approval, headers=headers).status_code == 202
        status = app.get(path, headers=headers).json()
        if decision == "approve":
            assert scout_calls == ["Education"]
            assert len(search_calls) == 3
            assert status["approval_action"] == "hosted_score"
            assert app.post(path + "/approve", json=approval, headers=headers).status_code == 409
            assert app.post(path + "/approve", json={
                "action": "hosted_score", "decision": "decline",
            }, headers=headers).status_code == 202
            assert scout_calls == ["Education"] and len(search_calls) == 3
        else:
            assert not scout_calls and len(search_calls) == 2
        assert app.get(path, headers=headers).json()["status"] == "completed"
        assert app.post(path + "/approve", json=approval, headers=headers).status_code == 409
