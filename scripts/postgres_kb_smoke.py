"""Exercise the PostgreSQL evidence store in the disposable Compose CI stack."""

import os
from uuid import uuid4

from services.contracts import IdeaCard
from services.kb.index import Index, SearchQuery


def main() -> None:
    if os.environ.get("VERDICT_CI_STORAGE_SMOKE") != "1":
        raise SystemExit("Run this evidence smoke test only in the disposable CI database.")
    index = Index(os.environ["VERDICT_KB_DATABASE"])
    assert index.database.postgres
    index.initialize()
    suffix = uuid4().hex
    phrase = f"Indigo graph notebook {suffix}"
    records = [
        IdeaCard.model_validate({
            "name": phrase, "summary": "Local graph layouts and sparse cosine retrieval.",
            "problem": "", "customer": "", "niche_tags": ["storage-check"], "source": source,
            "url": f"https://example.test/storage/{suffix}/{source}", "published_at": "2026-01-01",
            "fetched_at": "2026-01-01", "text": "Local graph layouts and sparse cosine retrieval.",
        })
        for source in ("github", "hackernews")
    ]
    before = index.revision()
    imported = index.ingest(records)
    assert imported.added == 1 and imported.deduplicated == 1
    assert index.revision() != before
    query = SearchQuery(query=phrase, sources={"hackernews"}, niches={"storage-check"})
    first = index.search(query)[0].evidence
    assert first.url == records[1].url
    assert index.ingest(records).added == 0
    reopened = Index(os.environ["VERDICT_KB_DATABASE"])
    second = reopened.search(query)[0].evidence
    assert (first.card_id, first.evidence_id) == (second.card_id, second.evidence_id)
    print("PostgreSQL evidence storage preserved deduplication, source filters and stable citations.")


if __name__ == "__main__":
    main()
