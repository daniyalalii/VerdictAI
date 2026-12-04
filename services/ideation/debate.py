import re

from services.critic.rules import normalized, safe_evidence, supports_quote
from services.discovery_contracts import (
    Debate,
    DebateDecision,
    IdeationRequest,
    Proposal,
)

EXISTING = re.compile(r"\b(?:already (?:supports?|offers?|provides?)|built.in support for)\b", re.IGNORECASE)
TOKEN = re.compile(r"\b[a-z][a-z-]{4,}\b")


def debate(request: IdeationRequest) -> Debate:
    records, _ = safe_evidence(request.evidence)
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
        if not supports_quote(gap.claim, [gap.evidence_id], records):
            decisions.append(DebateDecision(round=round_no, evidence_id=gap.evidence_id, disposition="unsupported"))
            continue
        hours = 20 if request.profile.team_size == 1 else 32
        if request.profile.available_hours < hours:
            decisions.append(DebateDecision(round=round_no, evidence_id=gap.evidence_id, disposition="unfit"))
            continue
        gap_terms = set(TOKEN.findall(normalized(gap.claim)))
        counter = next((item for item in records if item.evidence_id != gap.evidence_id and
                        EXISTING.search(item.quote) and len(set(TOKEN.findall(normalized(item.quote))) & gap_terms) >= 3
                        and supports_quote(item.quote, [item.evidence_id], records)), None)
        if counter is not None:
            decisions.append(DebateDecision(round=round_no, evidence_id=counter.evidence_id, disposition="defeated"))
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
