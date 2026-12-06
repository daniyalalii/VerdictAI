import json
from collections.abc import Callable
from pathlib import Path

from services.critic.rules import safe_evidence
from services.scoring_contracts import (
    SCORING_PROMPT_VERSION,
    ChatMessage,
    Completion,
    Judgment,
    ScoreReply,
    ScoringRequest,
)

ROOT = Path(__file__).resolve().parents[2]
CompletionProvider = Callable[[list[ChatMessage]], Completion]


def messages_for(request: ScoringRequest, rubric: dict) -> list[ChatMessage]:
    return [
        ChatMessage(role="system", content=(ROOT / "prompts" / "scoring-v2.txt").read_text(encoding="utf-8")),
        ChatMessage(role="user", content=json.dumps({
            "dimension": request.dimension,
            "rubric": rubric,
            "idea": request.idea,
            "student_fit": request.student_fit,
            "features": request.features,
            "evidence": [{"id": item.evidence_id, "quote": item.quote[:560], "source": item.source}
                         for item in request.evidence],
        }, ensure_ascii=False)),
    ]


class ScoringService:
    def __init__(self, local: CompletionProvider | None, hosted: CompletionProvider | None):
        self.local = local
        self.hosted = hosted

    def score(self, request: ScoringRequest) -> ScoreReply:
        records, _ = safe_evidence(request.evidence)
        rubric = json.loads((ROOT / "rubrics" / f"{request.dimension}-v1.json").read_text(encoding="utf-8"))
        reply = ScoreReply(judgment=None, rubric_version=rubric["version"], prompt_version=SCORING_PROMPT_VERSION)
        if not records:
            return reply.model_copy(update={"error": "No admissible evidence."})
        known = {record.evidence_id for record in records}
        messages = messages_for(request.model_copy(update={"evidence": records}), rubric)
        attempts: list[tuple[CompletionProvider, bool]] = []
        if self.local is not None:
            attempts.extend([(self.local, False), (self.local, False)])
        if self.hosted is not None and request.allow_hosted:
            attempts.append((self.hosted, True))
        for index, (provider, fallback) in enumerate(attempts):
            reply.retries = index
            reply.fallback = fallback
            try:
                if sum(len(message.content.encode("utf-8")) for message in messages) > 16_000:
                    raise ValueError("Scoring input exceeded the reserved token envelope")
                completion = provider(messages)
                reply.model = completion.model
                reply.tokens_in += completion.tokens_in
                reply.tokens_out += completion.tokens_out
                reply.cost_usd += completion.cost_usd
                data = json.loads(completion.text)
                if data == {"abstain": True}:
                    reply.error = "The model abstained."
                    return reply
                judgment = Judgment.model_validate(data)
                if not set(judgment.evidence_ids) <= known:
                    raise ValueError("Unknown evidence IDs")
                reply.judgment = judgment
                reply.error = None
                return reply
            except (OSError, ValueError, KeyError, TypeError, IndexError):
                reply.error = "The scoring backend returned no valid supported judgment."
        if not attempts:
            reply.error = "No approved scoring backend is configured."
        return reply
