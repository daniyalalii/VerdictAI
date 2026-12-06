import os
from threading import BoundedSemaphore
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException

from services.http_client import chat_completion
from services.scoring_contracts import Completion, HostedRequest
from services.scout_contracts import FetchRequest, FetchResult
from services.tools.egress import Egress
from services.validators.agents import budget

app = FastAPI(title="VerdictAI controlled tool layer")
egress = Egress(
    {name.strip() for name in os.environ.get("VERDICT_SCOUT_SOURCES", "").split(",") if name.strip()},
    {"github": os.environ.get("GITHUB_PUBLIC_API_TOKEN"), "producthunt": os.environ.get("PRODUCTHUNT_PUBLIC_TOKEN")},
)
hosted_slots = BoundedSemaphore(4)


@app.get("/health")
@app.get("/ready")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/fetch")
def fetch(request: FetchRequest) -> FetchResult:
    return egress.fetch(request)


@app.post("/hosted-score")
def hosted(request: HostedRequest) -> Completion:
    endpoint = os.environ.get("VERDICT_HOSTED_ENDPOINT", "")
    model = os.environ.get("VERDICT_HOSTED_MODEL", "")
    secret = os.environ.get("VERDICT_HOSTED_TOKEN")
    allowed = {"api.openai.com", "api.together.xyz", "api.groq.com"}
    parsed = urlsplit(endpoint)
    if not secret or not model or parsed.hostname not in allowed or parsed.scheme != "https" or parsed.username:
        raise HTTPException(503, "Hosted scoring provider unavailable")
    if parsed.port not in (None, 443):
        raise HTTPException(503, "Hosted scoring provider unavailable")
    config = budget()
    input_price = float(os.environ.get("VERDICT_HOSTED_INPUT_PRICE", "0"))
    output_price = float(os.environ.get("VERDICT_HOSTED_OUTPUT_PRICE", "0"))
    input_ceiling = sum(len(row.content.encode("utf-8")) for row in request.messages) + 128
    output_ceiling = config["max_output_tokens_per_attempt"]
    estimated = (input_ceiling * input_price + output_ceiling * output_price) / 1_000_000
    if (
        input_ceiling > config["max_estimated_input_tokens_per_attempt"] or
        not (input_price > 0 and output_price > 0 and
             0 < estimated <= config["max_hosted_cost_usd"] / config["scorer_dimensions"])
    ):
        raise HTTPException(409, "Hosted request exceeds its reserved scoring budget")
    if not hosted_slots.acquire(blocking=False):
        raise HTTPException(429, "Hosted scoring concurrency is at capacity")
    try:
        return Completion.model_validate(chat_completion(
            endpoint, model, [message.model_dump() for message in request.messages],
            timeout=4, token=secret, input_price=input_price, output_price=output_price, max_output=output_ceiling,
        ))
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        raise HTTPException(502, "Hosted provider did not return a completion") from None
    finally:
        hosted_slots.release()
