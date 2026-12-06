"""Run the synthetic retrieval regression gate and print actual measurements."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from services.contracts import IdeaCard
from services.kb.index import INDEX_VERSION, Index, SearchQuery

ROOT = Path(__file__).parent


def evaluate() -> dict:
    data = json.loads((ROOT / "fixtures.json").read_text(encoding="utf-8"))
    cards = [
        IdeaCard.model_validate({
            "name": item["name"], "summary": item["text"], "text": item["text"], "problem": "",
            "customer": "", "niche_tags": [item["niche"]],
            "url": f"https://example.test/kb-fixture/{index}",
            "source": ("hackernews", "github", "producthunt")[index % 3],
            "published_at": "2026-01-01", "fetched_at": "2026-02-01",
        })
        for index, item in enumerate(data["cards"])
    ]
    name_to_url = {card.name: str(card.url) for card in cards}
    ranks = []
    with TemporaryDirectory() as temporary:
        index = Index(Path(temporary) / "evaluation.sqlite3")
        index.initialize()
        index.ingest(cards)
        for sample in data["queries"]:
            urls = [str(hit.evidence.url) for hit in index.search(SearchQuery(query=sample["query"], limit=5))]
            ranks.append(next(
                (rank for rank, url in enumerate(urls, start=1) if url == name_to_url[sample["expected"]]),
                None,
            ))
    return {
        "queries": len(ranks), "data": "synthetic", "index_version": INDEX_VERSION,
        "recall_at_3": sum(rank is not None and rank <= 3 for rank in ranks) / len(ranks),
        "mrr_at_5": sum(1 / rank for rank in ranks if rank is not None) / len(ranks),
        "missed_at_5": [sample["query"] for sample, rank in zip(data["queries"], ranks, strict=True) if rank is None],
    }


def main() -> None:
    results = evaluate()
    print(json.dumps(results, indent=2))
    baseline = json.loads((ROOT / "baseline.json").read_text(encoding="utf-8"))
    for metric, minimum in baseline.items():
        if results[metric] < minimum:
            raise SystemExit(f"{metric} fell below the stored baseline {minimum}")


if __name__ == "__main__":
    main()
