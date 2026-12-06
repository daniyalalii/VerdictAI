"""Measure retrieval of human-labelled queries against an approved corpus snapshot."""

import argparse
import json
import os
from hashlib import sha256
from pathlib import Path
from statistics import mean
from typing import Any, Self, TypedDict

from pydantic import Field, model_validator

from services.contracts import Confidence, Contract, PublicURL, Text
from services.evidence_urls import canonical_url
from services.kb.index import Index, SearchQuery, terms


class QueryLabel(Contract):
    author: Text
    query: SearchQuery
    relevant_urls: list[PublicURL] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def check_label(self) -> Self:
        if not self.author.strip() or not terms(self.query.query):
            raise ValueError("Each query needs an author and searchable text")
        return self


class Baseline(Contract):
    query_set_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    recall_at_3: Confidence
    mrr_at_5: Confidence


class QueryIdentity(TypedDict):
    author: str
    query: dict[str, Any]
    relevant_urls: list[str]


class QueryOutcome(TypedDict):
    query: str
    relevant_cards: int
    recall_at_3: float
    reciprocal_rank_at_5: float


def query_set_id(rows: list[QueryLabel]) -> str:
    normalized: list[QueryIdentity] = []
    for row in rows:
        query = row.query.model_dump(mode="json", exclude={"limit"})
        query["sources"] = sorted(query["sources"])
        query["niches"] = sorted(query["niches"])
        normalized.append({
            "author": row.author.strip(),
            "query": query,
            "relevant_urls": sorted({canonical_url(str(url)) for url in row.relevant_urls}),
        })
    ordered = sorted(normalized, key=lambda row: row["query"]["query"].casefold())
    return sha256(json.dumps(ordered, sort_keys=True).encode("utf-8")).hexdigest()


def evaluate(index: Index, rows: list[QueryLabel], require_course_coverage: bool = False) -> dict:
    labels = {" ".join(terms(row.query.query)) for row in rows}
    if len(rows) != len(labels) or len(labels) < 20:
        raise ValueError("Provide at least 20 distinct human-authored retrieval queries")

    version = index.revision()
    coverage = index.coverage()
    meets_coverage = coverage.cards >= 1500 and sum(count > 0 for count in coverage.sources.values()) >= 3
    if require_course_coverage and not meets_coverage:
        raise ValueError("The course evaluation requires 1,500 deduplicated cards from at least three sources")

    cards_by_source = index.source_card_ids()
    outcomes: list[QueryOutcome] = []
    for number, row in enumerate(rows, start=1):
        relevant_urls = {canonical_url(str(url)) for url in row.relevant_urls}
        if not relevant_urls <= cards_by_source.keys():
            raise ValueError(f"Query {number} labels a source URL missing from the snapshot")
        relevant = {cards_by_source[key] for key in relevant_urls}
        hits = index.search(row.query.model_copy(update={"limit": 5}))
        ranked = [hit.evidence.card_id for hit in hits]
        reciprocal_rank = next((1 / rank for rank, card in enumerate(ranked, 1) if card in relevant), 0.0)
        outcomes.append({
            "query": row.query.query, "relevant_cards": len(relevant),
            "recall_at_3": len(set(ranked[:3]) & relevant) / len(relevant),
            "reciprocal_rank_at_5": reciprocal_rank,
        })

    if index.revision() != version:
        raise ValueError("The evidence store changed during evaluation. Rerun against a stable snapshot.")
    baseline = Baseline(
        query_set_sha256=query_set_id(rows),
        recall_at_3=mean(row["recall_at_3"] for row in outcomes),
        mrr_at_5=mean(row["reciprocal_rank_at_5"] for row in outcomes),
    )
    return {
        "corpus_revision": version, "coverage": coverage.model_dump(mode="json"),
        "meets_course_coverage": meets_coverage, "query_count": len(rows),
        **baseline.model_dump(), "queries": outcomes,
    }


def check_baseline(report: dict, baseline: Baseline) -> None:
    if report["query_set_sha256"] != baseline.query_set_sha256:
        raise ValueError("The baseline belongs to a different labelled query set")
    for metric in ("recall_at_3", "mrr_at_5"):
        if report[metric] < getattr(baseline, metric):
            raise ValueError(f"{metric} fell below the stored public-corpus baseline")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", type=Path, help="Human-authored relevance labels as JSONL")
    parser.add_argument("--index", default=os.environ.get("VERDICT_KB_DATABASE") or "var/kb.sqlite3")
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--require-course-coverage", action="store_true")
    args = parser.parse_args()
    try:
        rows = [
            QueryLabel.model_validate_json(line)
            for line in args.labels.read_text(encoding="utf-8").splitlines() if line.strip()
        ]
        report = evaluate(Index(args.index), rows, args.require_course_coverage)
        print(json.dumps(report, indent=2))
        if args.baseline:
            check_baseline(report, Baseline.model_validate_json(args.baseline.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
