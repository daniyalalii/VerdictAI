import json
from collections import OrderedDict
from threading import Lock
from time import monotonic, sleep, time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from protego import Protego

from services.http_client import NoRedirects
from services.scout_contracts import FetchRequest, FetchResult, Source
from services.tools.sources import API_HOSTS, get_source

ROBOTS_AGENT = "VerdictAI-CS4032"
USER_AGENT = f"{ROBOTS_AGENT}/1.0 (public educational project metadata)"


class Egress:
    def __init__(self, enabled: set[str], tokens: dict[str, str | None]):
        self.enabled = enabled
        self.tokens = tokens
        self.locks = {source: Lock() for source in API_HOSTS}
        self.next_call: dict[str, float] = {}
        self.robots: dict[str, tuple[float, Protego]] = {}
        self.cache: OrderedDict[str, tuple[float, FetchResult]] = OrderedDict()
        self.cache_lock = Lock()

    def open(self, source: Source, path: str, body: str | None, interval: float, *, robots=False) -> str:
        host = API_HOSTS[source]
        endpoint = f"https://{host}{path}"
        parsed = urlsplit(endpoint)
        if not path.startswith("/") or parsed.hostname != host or parsed.scheme != "https":
            raise ValueError("Domain denied")
        remaining = self.next_call.get(source, 0) - monotonic()
        if remaining > 3:
            raise OSError("Source is backing off")
        if remaining > 0:
            sleep(remaining)
        self.next_call[source] = monotonic() + interval
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if self.tokens.get(source) and not robots:
            headers["Authorization"] = "Bearer " + str(self.tokens[source])
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request(endpoint, data=body.encode() if body is not None else None, headers=headers)
        try:
            with build_opener(NoRedirects()).open(request, timeout=4) as response:
                payload = response.read(512_001)
        except HTTPError as error:
            if robots and error.code in (404, 410):
                return ""
            if error.code in (403, 429, 503):
                retry = error.headers.get("Retry-After", "")
                reset = error.headers.get("X-RateLimit-Reset", "")
                delay = max(
                    60.0, float(retry) if retry.isdigit() else 0,
                    float(reset) - time() if reset.isdigit() else 0,
                )
                self.next_call[source] = monotonic() + delay
            raise
        if len(payload) > 512_000:
            raise ValueError("Source payload exceeded limit")
        return payload.decode()

    def fetch(self, request: FetchRequest) -> FetchResult:
        source = request.source
        if source not in self.enabled:
            return FetchResult(source=source, cards=[], error="Source policy has not been enabled.")
        if source == "producthunt" and not self.tokens.get(source):
            return FetchResult(source=source, cards=[], error="Public Product Hunt token unavailable.")
        key = request.model_dump_json()
        with self.locks[source]:
            with self.cache_lock:
                cached = self.cache.get(key)
            if cached and cached[0] > monotonic():
                return cached[1].model_copy(update={"cache_hit": True})
            try:
                policy_entry = self.robots.get(source)
                if not policy_entry or policy_entry[0] < monotonic():
                    robots = Protego.parse(self.open(source, "/robots.txt", None, 1, robots=True))
                    self.robots[source] = (monotonic() + 3600, robots)
                else:
                    robots = policy_entry[1]
                minimum_intervals = {
                    "hackernews": 0.75,
                    "github": 2.0 if self.tokens.get(source) else 6.0,
                    "producthunt": 1.5,
                }
                interval = max(minimum_intervals[source], robots.crawl_delay(ROBOTS_AGENT) or 0)

                def load(path: str, body: str | None) -> object:
                    if not robots.can_fetch(f"https://{API_HOSTS[source]}{path}", ROBOTS_AGENT):
                        raise PermissionError("robots policy")
                    return json.loads(self.open(source, path, body, interval))

                result = get_source(request, load)
            except (ValueError, OSError, KeyError, TypeError, IndexError):
                return FetchResult(source=source, cards=[], error="Source unavailable or disallowed by policy.")
            with self.cache_lock:
                self.cache[key] = (monotonic() + 300, result)
                self.cache.move_to_end(key)
                if len(self.cache) > 300:
                    self.cache.popitem(last=False)
            return result
