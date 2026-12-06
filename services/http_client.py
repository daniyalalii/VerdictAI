import json
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_json(url: str, timeout: float, limit: int = 256_000) -> str:
    request = Request(url, headers={"Accept": "application/json"})
    with build_opener(NoRedirects()).open(request, timeout=timeout) as response:
        payload = response.read(limit + 1)
    if len(payload) > limit:
        raise ValueError("Downstream JSON exceeded its byte limit")
    return payload.decode()


def post_json(
    url: str, data: str, timeout: float, headers: dict[str, str] | None = None, limit: int = 256_000,
) -> str:
    request = Request(
        url, data=data.encode(), method="POST",
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    with build_opener(NoRedirects()).open(request, timeout=timeout) as response:
        payload = response.read(limit + 1)
    if len(payload) > limit:
        raise ValueError("Downstream JSON exceeded its byte limit")
    return payload.decode()


def chat_completion(
    endpoint: str, model: str, messages: list[dict[str, str]], timeout: float,
    token: str | None = None, input_price: float = 0, output_price: float = 0,
    max_output: int = 320,
) -> dict:
    body = json.dumps({"model": model, "messages": messages, "max_tokens": max_output, "temperature": 0})
    headers = {"Authorization": f"Bearer {token}"} if token else None
    response = json.loads(post_json(endpoint, body, timeout, headers))
    usage = response.get("usage") or {}
    tokens_in = int(usage.get("prompt_tokens", 0))
    tokens_out = int(usage.get("completion_tokens", 0))
    return {
        "text": response["choices"][0]["message"]["content"], "model": model, "tokens_in": tokens_in,
        "tokens_out": tokens_out, "cost_usd": (tokens_in * input_price + tokens_out * output_price) / 1_000_000,
    }
