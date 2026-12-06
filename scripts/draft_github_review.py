"""Pre-label local GitHub candidate review rows for human spot-checking only."""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

INPUT = Path("github_review_batch.csv")
OUTPUT = Path("github_review_batch.csv")
RATIONALE = Path("github_review_draft_rationale.csv")
FIELDS = ("id", "name", "description", "license", "license_ok", "human_approved")
RELEVANT = {
    "software": r"\b(software|application|app|program|tool|developer|development|code|coding|programming|api|sdk|cli|library|framework|database|repository|open source|web|browser|plugin|editor|terminal|server|platform|automation)\b",
    "ai": r"\b(ai|artificial intelligence|machine learning|deep learning|llm|language model|neural|computer vision|speech recognition|transcription|nlp|generative|inference|agent)\b",
}


def main() -> None:
    with INPUT.open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    rationale = []
    counts: Counter[str] = Counter()
    for row in rows:
        description = (row.get("description") or "").strip()
        hits = [label for label, pattern in RELEVANT.items() if re.search(pattern, description, re.I)]
        qualified = str(row.get("license_ok", "")).strip().casefold() in {"true", "1", "yes"}
        draft = "DRAFT_YES" if qualified and description and hits else "DRAFT_NO"
        row["human_approved"] = draft
        reason = "license_ok + non-empty description + keyword match: " + ", ".join(hits) if draft == "DRAFT_YES" else (
            "license not marked permissive" if not qualified else "description empty" if not description else "no relevance keyword match"
        )
        rationale.append({"id": row.get("id", ""), "name": row.get("name", ""), "draft": draft, "matched_categories": ",".join(hits), "reason": reason})
        counts[draft] += 1
    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    with RATIONALE.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rationale[0]) if rationale else ["id", "name", "draft", "matched_categories", "reason"])
        writer.writeheader()
        writer.writerows(rationale)
    print({"rows": len(rows), **counts, "draft_yes_are_not_approved": True, "rationale": str(RATIONALE)})


if __name__ == "__main__":
    main()
