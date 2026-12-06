"""Generate schema-valid, unverified retrieval/scorer/verdict review drafts."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from eval.retrieval.public import QueryLabel
from eval.tuning import Label
from jobs.finetune.data import Example
from services.contracts import (
    Dimension,
    DimensionScore,
    Goal,
    Profile,
    Verdict,
    VerdictInput,
)
from services.kb.index import Index, SearchQuery
from services.scoring_contracts import Judgment

INDEX = Index("var/review-draft-index.sqlite3")
SOURCES = {"hackernews", "github", "producthunt"}
QUERIES = [
    "AI coding assistants that help developers edit and explain code",
    "open source tools for debugging web applications",
    "developer platforms for building and deploying AI agents",
    "tools that help teams review and manage pull requests",
    "local and self-hosted alternatives for developer productivity",
    "observability and monitoring tools for software teams",
    "database tools for application developers",
    "browser automation and testing tools",
    "terminal and command line tools for developers",
    "tools for managing prompts and large language model workflows",
    "ways to visualize and understand code repositories",
    "tools for API testing and mocking during development",
    "AI tools that summarize or search technical documentation",
    "continuous integration and delivery tools for small teams",
    "software tools for learning Git and version control",
    "tools for managing cloud infrastructure and deployments",
    "developer tools that improve frontend performance",
    "open source tools for creating and testing web applications",
    "tools for capturing and replaying user sessions",
    "software for orchestrating multiple coding agents",
]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def main() -> None:
    cards = []
    with INDEX.database.connection() as db:
        rows = db.execute("SELECT data FROM card_sources ORDER BY card_id, url_key").fetchall()
    seen = set()
    from services.contracts import IdeaCard
    for (raw,) in rows:
        card = IdeaCard.model_validate_json(raw)
        if card.id not in seen:
            cards.append(card)
            seen.add(card.id)
    if len(cards) < 82 or len({card.source for card in cards}) < 3:
        raise SystemExit(f"Need at least 82 unique local sample cards from all three sources; found {len(cards)}")

    queries, mappings = [], []
    for number, text in enumerate(QUERIES, 1):
        hits = INDEX.search(SearchQuery(query=text, sources=SOURCES, niches={"devtools"}, limit=8))
        if not hits:
            raise SystemExit(f"No collected-index hits for draft retrieval query {number}: {text}")
        relevant = []
        for rank, hit in enumerate(hits[:2], 1):
            url = str(hit.evidence.url)
            if url not in relevant:
                relevant.append(url)
                mappings.append({"draft_query_id": f"Q{number:02d}", "rank": rank,
                                 "card_id": hit.evidence.card_id, "evidence_id": hit.evidence.evidence_id,
                                 "source": hit.evidence.source, "url": url,
                                 "review_status": "DRAFT_RELEVANCE_REQUIRES_HUMAN_VERIFICATION"})
        label = QueryLabel(author="DRAFT — AI-generated; human relevance review required",
                           query=SearchQuery(query=text, sources=SOURCES, niches={"devtools"}, limit=8),
                           relevant_urls=relevant)
        queries.append(label.model_dump(mode="json"))
    write_jsonl(Path("eval/retrieval/query_template.jsonl"), queries)
    with Path("eval/retrieval/query_card_map.csv").open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(mappings[0]))
        writer.writeheader()
        writer.writerows(mappings)

    # Reserve distinct source cards for the two review datasets. These heuristic
    # labels are deliberately marked unverified and are not evidence of quality.
    scorer_cards, calibration_cards = cards[:40], cards[40:80]
    scorer_rows = []
    for index, (card, dimension) in enumerate(zip(scorer_cards, list(Dimension) * 7), 1):
        hits = INDEX.search(SearchQuery(query=f"{card.name} {card.summary}"[:3500], sources=SOURCES, limit=8))
        hit = next((item for item in hits if item.evidence.card_id == card.id), None)
        if hit is None:
            continue
        evidence = hit.evidence
        score = 3.0
        text = f"{card.name} {card.summary} {card.text}".casefold()
        if any(term in text for term in ("open source", "ai", "automation", "developer", "agent")):
            score = 4.0
        if any(term in text for term in ("deprecated", "abandoned", "toy", "unmaintained")):
            score = 1.5
        judgment = Judgment(score=score, confidence=0.25, evidence_ids=[evidence.evidence_id],
                            reason="Draft heuristic from the card text; human reviewer must assess relevance and score.")
        user_text = (f"DRAFT — VERIFY BEFORE USE\nIdea: {card.name}\nSummary: {card.summary}\n"
                     f"Dimension: {dimension.value}\nEvidence ID: {evidence.evidence_id}\n"
                     f"Source: {evidence.source}\nURL: {evidence.url}\nQuote: {evidence.quote}")
        example = Example(id=f"draft-{index:03d}", idea_id=card.id, dimension=dimension,
                          evidence_ids=[evidence.evidence_id], split="train", hand_checked=False,
                          checked_by=None, messages=[
                              {"role": "system", "content": "DRAFT label only. Human verification is required before training."},
                              {"role": "user", "content": user_text},
                              {"role": "assistant", "content": judgment.model_dump_json()},
                          ])
        scorer_rows.append(example.model_dump(mode="json"))
    if len(scorer_rows) < 40:
        raise SystemExit(f"Could ground only {len(scorer_rows)} scorer drafts in the index")
    scorer_rows = scorer_rows[:40]
    write_jsonl(Path("var/scorer-dataset.jsonl"), scorer_rows)

    labels = []
    expected_cycle = [Verdict.GO, Verdict.PIVOT, Verdict.NO_GO, Verdict.INSUFFICIENT]
    for index, card in enumerate(calibration_cards):
        hits = INDEX.search(SearchQuery(query=f"{card.name} {card.summary}"[:3500], sources=SOURCES, limit=8))
        hit = next((item for item in hits if item.evidence.card_id == card.id), None)
        if hit is None:
            continue
        ev = hit.evidence
        # Plausible shell case; all six dimension judgements cite a retrieved
        # card snippet. Expected verdicts are a balanced draft cycle, not truth.
        evidence = [ev]
        scores = [DimensionScore(dimension=d, score=3.0, confidence=0.25,
                                 evidence_ids=[ev.evidence_id], features={"draft": True},
                                 reason="Draft score; requires human review.", rubric_version="draft-unreviewed",
                                 model="human-review-draft") for d in Dimension]
        case = VerdictInput(
            idea_id=card.id, version=1, run_id=f"draft-review-{index + 1:03d}",
            profile=Profile(user_id="review-draft", skills=["software development"], hours_per_week=10,
                            weeks_available=10, team_size=2, compute="laptop", goal=Goal.PORTFOLIO,
                            interests=["developer tools"]),
            evidence=evidence, scores=scores, estimated_hours=200,
        )
        row = Label(idea_id=card.id, labelled_by=["DRAFT — HUMAN REVIEW REQUIRED"],
                    partition="calibration" if index < 20 else "holdout",
                    expected=expected_cycle[index % len(expected_cycle)], case=case)
        labels.append(row.model_dump(mode="json"))
    if len(labels) < 40:
        raise SystemExit(f"Could ground only {len(labels)} calibration drafts in the index")
    labels = labels[:40]
    Path("var/verdict-labels.json").write_text(json.dumps(labels, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # Generic review CSV provides an easy queue with an explicit draft warning.
    with Path("labels_for_review.csv").open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["kind", "row_id", "idea_id", "label_or_dimension", "evidence_ids", "human_review_status"])
        for row in scorer_rows:
            writer.writerow(["scorer", row["id"], row["idea_id"], row["dimension"], ";".join(row["evidence_ids"]), "DRAFT_REQUIRES_HUMAN_VERIFICATION"])
        for row in labels:
            writer.writerow(["verdict", row["run_id"] if "run_id" in row else row["case"]["run_id"], row["idea_id"], row["expected"], ";".join(e["evidence_id"] for e in row["case"]["evidence"]), "DRAFT_REQUIRES_HUMAN_VERIFICATION"])
    # Schema round-trip checks guard against producing malformed review files.
    [QueryLabel.model_validate(row) for row in queries]
    [Example.model_validate(row) for row in scorer_rows]
    [Label.model_validate(row) for row in labels]
    print(json.dumps({"retrieval_queries": len(queries), "retrieval_card_mappings": len(mappings),
                      "scorer_examples": len(scorer_rows), "calibration_cases": len(labels),
                      "draft_status": "all generated labels require human verification"}, indent=2))


if __name__ == "__main__":
    main()
