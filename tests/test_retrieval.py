from datetime import date

import pytest
from fastapi.testclient import TestClient

from jobs.ingestion.migrate_legacy import copy_snapshot
from services.contracts import IdeaCard
from services.kb.index import Index, SearchQuery
from services.kb.main import create_app


def card(name, text, url, source, **fields):
    return IdeaCard.model_validate({
        "name": name, "summary": text, "problem": "", "customer": "", "niche_tags": ["coursework"],
        "source": source, "url": url, "published_at": "2026-01-01", "fetched_at": "2026-02-01",
        "text": text, **fields,
    })


def test_reingestion_and_original_citations(tmp_path):
    path = tmp_path / "index.sqlite3"
    index = Index(path)
    index.initialize()
    planner = card("Quiet planner", "Offline deadline reminders for courses", "https://example.test/item?id=1", "hackernews")
    other = card("Shared board", "Organize group project notes", "https://example.test/item?id=2", "hackernews")
    syndication = card("Quiet planner", planner.text, "https://example.test/mirror", "github")
    imported = index.ingest([planner, other, syndication])
    assert imported.added == 2 and imported.deduplicated == 1
    assert imported.coverage.sources == {"hackernews": 2, "github": 1}
    query = SearchQuery(query="Quiet planner", sources={"hackernews"})
    before = index.search(query)[0].evidence
    assert str(before.url) == str(planner.url)
    assert index.ingest([planner, other, syndication]).added == 0
    after = index.search(query)[0].evidence
    assert before.evidence_id == after.evidence_id and before.card_id == after.card_id
    assert before.card_id != index.search(SearchQuery(query="Shared board"))[0].evidence.card_id
    with TestClient(create_app(path)) as client:
        reply = client.post("/search", json={"query": "Quiet planner", "sources": ["github"]})
        assert reply.status_code == 200
        evidence = reply.json()[0]["evidence"]
        assert evidence["card_id"] == before.card_id
        assert evidence["origin_id"] == before.origin_id
        assert evidence["url"] == str(syndication.url)


def test_date_niche_and_query_filters(tmp_path):
    index = Index(tmp_path / "index.sqlite3")
    index.initialize()
    index.ingest([
        card("Quiet planner", "Offline deadline reminders", "https://example.test/1", "hackernews"),
        card("Plant journal", "Watering reminders", "https://example.test/2", "producthunt",
             published_at="2026-02-15", niche_tags=["gardening"]),
    ])
    query = SearchQuery(query="reminders", since=date(2026, 2, 1), niches={"gardening"})
    hits = index.search(query)
    assert len(hits) == 1 and hits[0].evidence.source == "producthunt"
    assert index.search(SearchQuery(query="reminders", niches={"unmatched"})) == []
    assert index.search(SearchQuery(query="!!!")) == []


def test_legacy_snapshot_copy_preserves_sources_vectors_and_citation_ids(tmp_path):
    source = tmp_path / "legacy.sqlite3"
    legacy = Index(source)
    legacy.initialize()
    text = "Offline deadline reminders"
    legacy.ingest([
        card("Quiet planner", text, "https://example.test/mirror", "github"),
        card("Quiet planner", text, "https://example.test/item?id=11", "hackernews"),
    ])
    query = SearchQuery(query="Quiet planner", sources={"hackernews"})
    before = legacy.search(query)[0].evidence
    target = Index(tmp_path / "converted.sqlite3")
    assert copy_snapshot(source, target) == {"cards": 1, "card_sources": 2, "chunks": 2}
    after = target.search(query)[0].evidence
    assert (before.card_id, before.evidence_id, before.url) == (after.card_id, after.evidence_id, after.url)
    assert target.coverage() == legacy.coverage()
    with pytest.raises(ValueError, match="already contains cards"):
        copy_snapshot(source, target)
    assert target.search(query)[0].evidence.evidence_id == before.evidence_id
