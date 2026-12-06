"""Generate grouped draft-labeling candidates from a reviewed public snapshot."""

import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from jobs.finetune.data import reserved
from jobs.finetune.draft import Candidate
from services.contracts import Dimension, IdeaCard
from services.evidence_urls import canonical_url
from services.kb.index import Index, SearchQuery
from services.scoring_contracts import ScoringRequest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--verdict-labels", type=Path, required=True)
    parser.add_argument("--max-ideas", type=int, default=100)
    args = parser.parse_args()
    excluded = reserved(args.verdict_labels)
    cards = [IdeaCard.model_validate_json(line) for line in args.snapshot.read_text(encoding="utf-8").splitlines()
             if line.strip()]
    ideas: dict[str, IdeaCard] = {}
    for card in cards:
        idea_id = sha256(canonical_url(str(card.origin_url or card.url)).encode()).hexdigest()
        if idea_id not in excluded:
            ideas.setdefault(idea_id, card)
    picked = sorted(ideas.items())[:args.max_ideas]
    if len(picked) < 65:
        parser.error("Supply at least 65 independent approved ideas before drafting split candidates")
    eligible = []
    with TemporaryDirectory() as directory:
        index = Index(Path(directory) / "dataset-index.sqlite3")
        index.initialize()
        index.ingest(cards)
        for idea_id, card in picked:
            hits = index.search(SearchQuery(query=f"{card.name} {card.summary}"[:3500], limit=8))
            if len(hits) >= 3:
                eligible.append((idea_id, card, [hit.evidence for hit in hits]))
    if len(eligible) < 65:
        parser.error("Fewer than 65 ideas returned at least three potentially relevant records")
    for position, (idea_id, card, evidence) in enumerate(eligible):
        split: Literal["train", "validation", "test"] = (
            "test" if position < 10 else ("validation" if position < 15 else "train")
        )
        for dimension in Dimension:
            print(Candidate(
                id=f"{idea_id}-{dimension}", idea_id=idea_id, split=split,
                request=ScoringRequest(
                    dimension=dimension, idea=f"{card.name} — {card.summary}", student_fit={},
                    evidence=evidence, features={"n_sources": len(evidence)},
                ),
            ).model_dump_json())


if __name__ == "__main__":
    main()
