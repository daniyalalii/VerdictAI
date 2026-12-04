import re
from collections import Counter, defaultdict
from typing import Literal

from services.contracts import Evidence
from services.critic.rules import normalized, safe_evidence
from services.discovery_contracts import Analysis, AnalysisRequest, Gap, Niche

GAP = re.compile(
    r"\b(?:missing|lacks?|cannot|can't|unable|difficult|manual|wish|need(?:s|ed)?|"
    r"painful|lost|double[- ]booked|does not support|doesn't support|no support for)\b",
    re.IGNORECASE,
)
LAUNCH = re.compile(r"\b(?:launch(?:ed|es|ing)?|released|announcing|introducing)\b", re.IGNORECASE)


def analyze(request: AnalysisRequest) -> Analysis:
    records, _ = safe_evidence(request.evidence)
    clusters: dict[str, dict[str, Evidence]] = defaultdict(dict)
    gaps = []
    seen_gaps: set[tuple[str, str]] = set()
    fallback = request.niche.casefold() if request.niche else "general"
    for record in records:
        tags = tuple(dict.fromkeys(tag.casefold() for tag in record.niche_tags if tag.strip())) or (fallback,)
        if request.niche:
            tags = tuple(tag for tag in tags if tag == fallback)
        for tag in tags:
            clusters[tag].setdefault(record.card_id, record)
            signal = next((sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", record.quote)
                           if len(sentence) >= 15 and GAP.search(sentence)), None)
            if signal and (tag, normalized(signal)) not in seen_gaps:
                gaps.append(Gap(claim=signal, niche=tag, evidence_id=record.evidence_id))
                seen_gaps.add((tag, normalized(signal)))
    niches = []
    for name, grouped in clusters.items():
        mentions: Counter[str] = Counter()
        launches: Counter[str] = Counter()
        for record in grouped.values():
            if record.published_at:
                month = record.published_at.strftime("%Y-%m")
                mentions[month] += 1
                if record.source == "producthunt" or LAUNCH.search(record.quote):
                    launches[month] += 1
        monthly = [mentions[key] for key in sorted(mentions)]
        slope = (monthly[-1] - monthly[0]) / (len(monthly) - 1) if len(monthly) > 1 else 0
        trend: Literal["rising", "flat", "saturated"] = "rising" if slope > 0 else "flat"
        if len(grouped) >= 8 and sum(launches.values()) >= len(grouped) / 2 and slope <= 0:
            trend = "saturated"
        niches.append(Niche(
            name=name, coverage=len(grouped), trend=trend, slope=slope,
            monthly_mentions=dict(sorted(mentions.items())),
            monthly_launches=dict(sorted(launches.items())),
        ))
    return Analysis(niches=sorted(niches, key=lambda row: (-row.coverage, row.name)), gaps=gaps)
