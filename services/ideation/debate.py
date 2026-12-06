import re

from services.contracts import Evidence
from services.critic.rules import normalized, safe_evidence, supports_quote
from services.discovery_contracts import (
    Debate,
    DebateDecision,
    Gap,
    IdeationRequest,
    Proposal,
)
from services.evidence_urls import canonical_url

EXISTING = re.compile(r"\b(?:already (?:supports?|offers?|provides?)|built.in support for)\b", re.IGNORECASE)
TOKEN = re.compile(r"\b[a-z][a-z-]{4,}\b")
UNCERTAIN = re.compile(
    r"\b(?:not|never|cannot|can't|doesn't|without|may|might|could|if|whether|planned|proposed)\b",
    re.IGNORECASE,
)
COMMON = {"already", "allows", "application", "could", "existing", "feature", "needs",
          "provides", "should", "software", "supports", "there", "their", "users", "would"}


def objection(gap: Gap, origin: Evidence, records: list[Evidence]) -> Evidence | None:
    gap_terms = set(TOKEN.findall(normalized(gap.claim))) - COMMON
    origin_key = origin.origin_id or canonical_url(str(origin.url))
    niche = normalized(gap.niche)
    for item in records:
        if (item.origin_id or canonical_url(str(item.url))) == origin_key:
            continue
        if niche != "general" and item.niche_tags and niche not in {normalized(tag) for tag in item.niche_tags}:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", item.quote):
            cue = EXISTING.search(sentence)
            if cue is None or sentence.rstrip().endswith("?") or UNCERTAIN.search(sentence):
                continue
            feature_terms = set(TOKEN.findall(normalized(sentence[cue.end():]))) - COMMON
            if len(feature_terms & gap_terms) >= 3 and supports_quote(sentence, [item.evidence_id], records):
                return item
    return None


def debate(request: IdeationRequest) -> Debate:
    records, _ = safe_evidence(request.evidence)
    by_id = {record.evidence_id: record for record in records}
    selected = []
    decisions = []
    known_niches = {niche.name: niche for niche in request.analysis.niches}
    interests = {normalized(interest) for interest in request.profile.interests}
    candidates = sorted(request.analysis.gaps, key=lambda gap: (
        gap.niche not in interests,
        known_niches[gap.niche].trend == "saturated" if gap.niche in known_niches else False,
        gap.niche, gap.evidence_id,
    ))
    for round_no, gap in enumerate(candidates[:3], start=1):
        origin = by_id.get(gap.evidence_id)
        if origin is None or not supports_quote(gap.claim, [gap.evidence_id], records):
            decisions.append(DebateDecision(round=round_no, evidence_id=gap.evidence_id, disposition="unsupported"))
            continue
        hours = 20 if request.profile.team_size == 1 else 32
        if request.profile.available_hours < hours:
            decisions.append(DebateDecision(round=round_no, evidence_id=gap.evidence_id, disposition="unfit"))
            continue
        counter = objection(gap, origin, records)
        if counter is not None:
            decisions.append(DebateDecision(
                round=round_no, evidence_id=counter.evidence_id, gap_evidence_id=gap.evidence_id,
                disposition="defeated",
            ))
            continue
        excerpt = " ".join(gap.claim.split()[:8]).rstrip(".!?")
        selected.append(Proposal(
            title=f"{gap.niche.title()} prototype · {excerpt}"[:115],
            idea=f"Build a small {gap.niche} prototype for the users described in the cited gap. "
                 f"The first release should address this observed problem: {gap.claim[:900]} "
                 "Scope it to one testable workflow with a local demonstration.",
            niche=gap.niche, gap=gap, estimated_hours=hours,
        ))
        decisions.append(DebateDecision(round=round_no, evidence_id=gap.evidence_id, disposition="advances"))
    return Debate(proposals=selected, decisions=decisions)
