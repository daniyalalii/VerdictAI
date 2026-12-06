import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from eval.retrieval.public import Baseline, QueryLabel, check_baseline, evaluate
from jobs.ingestion.export_public import checksum, export_snapshot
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


def test_public_evaluator_requires_distinct_labels_and_checks_the_baseline(tmp_path):
    index = Index(tmp_path / "labelled-index.sqlite3")
    index.initialize()
    planner = card("Attendance notebook", "Offline attendance tracking", "https://example.test/planner", "github")
    mirror = card("Attendance notebook", planner.text, "https://example.test/mirror", "hackernews")
    index.ingest([planner, mirror])
    labels = [
        QueryLabel.model_validate({
            "author": "Recorded fixture", "query": {"query": f"attendance notebook query {number}"},
            "relevant_urls": [str(planner.url), str(mirror.url)],
        })
        for number in range(20)
    ]
    report = evaluate(index, labels)
    assert report["query_count"] == 20 and report["recall_at_3"] == 1.0 and report["mrr_at_5"] == 1.0
    assert all(row["relevant_cards"] == 1 for row in report["queries"])
    baseline = Baseline(query_set_sha256=report["query_set_sha256"], recall_at_3=1, mrr_at_5=1)
    check_baseline(report, baseline)
    assert evaluate(index, list(reversed(labels)))["query_set_sha256"] == baseline.query_set_sha256
    with pytest.raises(ValueError, match="fell below"):
        check_baseline({**report, "recall_at_3": 0.1}, baseline)
    with pytest.raises(ValueError, match="different labelled query set"):
        check_baseline({**report, "query_set_sha256": "0" * 64}, baseline)
    with pytest.raises(ValueError, match="20 distinct"):
        evaluate(index, labels[:-1] + [labels[0]])
    with pytest.raises(ValueError, match="1,500"):
        evaluate(index, labels, require_course_coverage=True)


def test_export_preserves_public_citations_and_excludes_account_tables(tmp_path):
    index = Index(tmp_path / "app.sqlite3")
    index.database.migrate()
    assert index.database.create_user("example-user", "private@example.test", "hash")
    index.initialize()
    index.ingest([
        card("Public planning board", "A local planning board", "https://example.test/board", "github"),
    ])
    query = SearchQuery(query="Public planning board")
    original = index.search(query)[0].evidence
    destination = tmp_path / "public-snapshot"
    manifest = export_snapshot(index, destination)
    assert manifest["coverage"]["cards"] == 1
    assert not manifest["meets_course_coverage"]
    for name, digest in manifest["sha256"].items():
        assert checksum(destination / name) == digest
    assert json.loads((destination / "manifest.json").read_text(encoding="utf-8")) == manifest
    assert "private@example.test" not in (destination / "cards.jsonl").read_text(encoding="utf-8")
    exported = Index(destination / "evidence.sqlite3")
    copied = exported.search(query)[0].evidence
    assert copied.evidence_id == original.evidence_id
    with exported.database.connection() as connection:
        tables = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    assert {name for (name,) in tables} == {"cards", "card_sources", "chunks", "index_metadata"}
    failed = tmp_path / "invalid-course-snapshot"
    with pytest.raises(ValueError, match="1,500"):
        export_snapshot(index, failed, require_course_coverage=True)
    assert not failed.exists()
