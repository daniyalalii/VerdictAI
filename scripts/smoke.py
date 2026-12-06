"""Exercise the gateway through its HTTP API on an isolated test environment."""

import argparse
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4


def check(base: str) -> None:
    base = base.rstrip("/")

    def request(path: str, body: dict | None = None, method: str = "GET", token: str = "", timeout: int = 15) -> bytes:
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        if body is not None:
            headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode() if body is not None else None
        with urlopen(Request(base + path, data=data, headers=headers, method=method), timeout=timeout) as response:
            return response.read()

    assert json.loads(request("/ready"))["status"] == "ok"
    assert b"VerdictAI" in request("/")
    config = json.loads(request("/app-config"))
    api = json.loads(request("/openapi.json"))
    assert config.get("api_revision") == "verdictai-ui-v2", "Preview is running a stale backend"
    assert "post" in api["paths"].get("/discover", {}), "Discover must accept POST"
    assert "get" in api["paths"].get("/metrics", {}), "Metrics must accept GET"
    assert "request_hosted" in api["components"]["schemas"]["IdeaInput"]["properties"], (
        "Validate must accept the browser's request_hosted field"
    )
    try:
        request("/profile")
    except HTTPError as error:
        assert error.code == 401, f"Expected 401 for anonymous profile, got {error.code}"
    else:
        raise AssertionError("Anonymous profile access succeeded")

    credentials = {"email": f"smoke-{uuid4().hex}@example.test", "password": uuid4().hex}
    request("/auth/register", credentials, "POST")
    token = json.loads(request("/auth/login", credentials, "POST"))["access_token"]
    profile = {
        "skills": ["Python"], "hours_per_week": 10, "weeks_available": 10,
        "team_size": 2, "compute": "laptop", "goal": "portfolio", "interests": [],
    }
    assert json.loads(request("/profile", profile, "PUT", token))["version"] == 1
    started = json.loads(request("/validate", {
        "title": "Synthetic smoke check",
        "description": "A throwaway validation case for smoke testing the deployment.",
        "estimated_hours": 10,
        "request_hosted": False,
        "request_deep_search": False,
    }, "POST", token))
    run_path = f"/runs/{started['run_id']}"
    stream = request(run_path + "/events", token=token, timeout=115)
    assert b"event: trace" in stream and b"event: done" in stream
    run = json.loads(request(run_path, token=token))
    assert run["status"] == "completed", run["status"]
    assert len(run["result"]["scores"]) == 6
    metrics = json.loads(request("/metrics", token=token))
    assert metrics["sample_size"] > 0 and sum(metrics["verdicts"].values()) > 0
    discovery = json.loads(request("/discover", {"niche": f"smoke-{uuid4().hex}"}, "POST", token))
    discovery_path = f"/runs/{discovery['run_id']}"
    assert b"event: done" in request(discovery_path + "/events", token=token, timeout=115)
    discovered = json.loads(request(discovery_path, token=token))
    assert discovered["status"] == "completed" and isinstance(discovered["recommendations"], list)
    print(f"Verified browser API contract, account, profile, metrics, Validate {started['run_id']} and Discover {discovery['run_id']}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url")
    check(parser.parse_args().base_url)
