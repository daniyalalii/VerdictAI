"""Check Redis load, reuse, and invalidation in the disposable Compose CI stack."""

import json
import os
from uuid import uuid4

from services.cache import Cache
from services.contracts import Goal, Profile
from services.http_client import post_json
from services.orchestrator.replay import replay_case
from services.orchestrator.validation import (
    Validation,
    knowledge_client,
    scoring_client,
    verdict_client,
    what_if_client,
)
from services.profile.repository import Database


def main() -> None:
    if os.environ.get("VERDICT_CI_STORAGE_SMOKE") != "1":
        raise SystemExit("Run this cache smoke test only in the disposable CI environment.")
    kb = os.environ["VERDICT_KB_URL"]
    engine = os.environ["VERDICT_SERVICE_URL"]
    worker = Validation(
        Database(os.environ["VERDICT_DATABASE"]), verdict_client(engine), knowledge_client(kb),
        scoring_client(None), what_if_client(engine), cache=Cache(os.environ["VERDICT_REDIS_URL"]),
        kb_url=kb, verdict_url=engine,
    )

    key = uuid4().hex
    title = f"Paprika garden canopy {key}"
    url = f"https://example.test/redis/{key}"
    _, cached = worker.search_with_status(title)
    assert not cached, "A new retrieval query must miss the cache"
    _, cached = worker.search_with_status(title)
    assert cached, "The same query and corpus revision should hit Redis"
    post_json(kb + "/scout-import", json.dumps({"cards": [{
        "name": title, "summary": "Canopy scheduling for community gardens.", "problem": "", "customer": "",
        "niche_tags": ["storage-check"], "source": "github", "url": url,
        "published_at": "2026-01-01", "fetched_at": "2026-01-01", "text": title,
    }]}), 5)
    results, cached = worker.search_with_status(title)
    assert not cached and any(str(item.url) == url for item in results), "Import should invalidate the cached query"
    _, cached = worker.search_with_status(title)
    assert cached

    profile = Profile(
        user_id="cache-smoke-" + key, goal=Goal.PORTFOLIO, skills=["python"], hours_per_week=10, weeks_available=10,
        team_size=2, compute="laptop", interests=[],
    )
    case = replay_case("cache-first", "idea-first", profile)
    verdict, cached = worker.compute(case, [])
    assert not cached and verdict.score == 70.5
    identical = case.model_copy(update={"run_id": "cache-second", "idea_id": "idea-second", "version": 2})
    reused, cached = worker.compute(identical, [])
    assert cached and reused.run_id == identical.run_id and reused.idea_id == identical.idea_id
    assert reused.version == identical.version
    changed = identical.model_copy(update={
        "profile": profile.model_copy(update={"version": profile.version + 1, "team_size": 1}),
    })
    revised, cached = worker.compute(changed, [])
    assert not cached and revised.verdict == "NO-GO"
    print("Redis retrieval and verdict caches hit, invalidated after corpus/profile changes, and preserved run identity.")


if __name__ == "__main__":
    main()
