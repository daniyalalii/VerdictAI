import re
from unicodedata import normalize

from services.contracts import Evidence

INSTRUCTIONS = re.compile(
    r"ignore\s+(?:(?:all|the)\s+)?(?:prior|previous|above)\s+(?:messages|instructions)"
    r"|(?:reveal|disclose|print)\s+(?:the\s+)?(?:system prompt|secret|api key)"
    r"|(?:^|\s)(?:system|developer|assistant)\s*:"
    r"|<\|(?:system|assistant|developer|im_start)\|>|\[/?INST\]",
    re.IGNORECASE | re.MULTILINE,
)


def normalized(text: str) -> str:
    return " ".join(normalize("NFKC", text).casefold().split())


def safe_evidence(records: list[Evidence]) -> tuple[list[Evidence], int]:
    permitted = [record for record in records if not INSTRUCTIONS.search(normalized(record.quote))]
    return permitted, len(records) - len(permitted)


def supports_quote(claim: str, cited_ids: list[str], records: list[Evidence]) -> bool:
    """Check an attributable extractive claim. Bare IDs and paraphrases require review."""
    quote = normalized(claim)
    if len(quote) < 12 or INSTRUCTIONS.search(quote):
        return False
    indexed = {record.evidence_id: normalized(record.quote) for record in records}
    return bool(cited_ids) and all(reference in indexed for reference in cited_ids) and any(
        quote in indexed[reference] for reference in cited_ids
    )
