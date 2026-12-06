import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from html.parser import HTMLParser
from urllib.parse import urlencode

from services.contracts import IdeaCard
from services.critic.rules import INSTRUCTIONS, normalized
from services.scout_contracts import FetchRequest, FetchResult

API_HOSTS = {
    "hackernews": "hn.algolia.com",
    "github": "api.github.com",
    "producthunt": "api.producthunt.com",
}
PRODUCT_HUNT_POSTS = """
query VerdictAIScout($first: Int!, $after: String) {
  posts(first: $first, after: $after, order: NEWEST) {
    edges { node { name tagline description url createdAt } }
    pageInfo { endCursor hasNextPage }
  }
}
"""
Load = Callable[[str, str | None], object]
EMAIL = re.compile(r"\b[^\s@]+@[^\s@]+\.[a-z]{2,}\b", re.IGNORECASE)


class VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.text: list[str] = []
        self.hidden = 0

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.text.append(data)

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style", "textarea"}:
            self.hidden += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "textarea"} and self.hidden:
            self.hidden -= 1


def clean(value: object, limit: int) -> str:
    parser = VisibleText()
    parser.feed(str(value or "")[:40_000])
    return EMAIL.sub("[redacted email]", " ".join(" ".join(parser.text).split()))[:limit]


def card(
    request: FetchRequest, name: object, text: object, url: object, published: object,
    origin: object | None = None, tags: list[str] | None = None,
) -> IdeaCard | None:
    title, description = clean(name, 160), clean(text, 2400)
    if not title or not description or INSTRUCTIONS.search(normalized(title + " " + description)):
        return None
    try:
        return IdeaCard.model_validate({
            "name": title, "summary": description[:500], "problem": "", "customer": "",
            "niche_tags": tags or [request.niche], "source": request.source,
            "url": url, "origin_url": origin, "published_at": published,
            "fetched_at": datetime.now(UTC).date(), "text": description,
        })
    except ValueError:
        return None


def get_source(request: FetchRequest, load: Load) -> FetchResult:
    cards: list[IdeaCard] = []
    blocked = 0
    next_cursor: str | None = None
    if request.source == "hackernews":
        current_year = datetime.now(UTC).year
        year, page = current_year, 0
        # Existing cursor files contain numeric Firebase feed offsets. Resume at
        # the start of the Algolia feed because its pages have a different order.
        if request.cursor and not re.fullmatch(r"[0-9]{1,3}|1000", request.cursor):
            try:
                year_text, page_text = request.cursor.split(":", maxsplit=1)
                year, page = int(year_text), int(page_text)
            except ValueError:
                raise ValueError("Invalid Hacker News cursor") from None
        if not 2007 <= year <= current_year or not 0 <= page < 500:
            raise ValueError("Invalid Hacker News cursor")
        year_start = int(datetime(year, 1, 1, tzinfo=UTC).timestamp())
        next_year_start = int(datetime(year + 1, 1, 1, tzinfo=UTC).timestamp())
        params = urlencode({
            "tags": "show_hn",
            "query": request.niche.replace("-", " "),
            "numericFilters": f"created_at_i>={year_start},created_at_i<{next_year_start}",
            "hitsPerPage": request.limit,
            "page": page,
        })
        result = load(f"/api/v1/search_by_date?{params}", None)
        if not isinstance(result, dict) or not isinstance(result.get("hits"), list):
            raise ValueError("Invalid Hacker News Search API result")
        for record in result["hits"][:request.limit]:
            if not isinstance(record, dict) or record.get("objectID") is None:
                continue
            title = str(record.get("title") or "").removeprefix("Show HN: ").strip()
            published = str(record.get("created_at") or "")[:10]
            converted = card(
                request, title, record.get("story_text") or title,
                f"https://news.ycombinator.com/item?id={record['objectID']}",
                published, record.get("url"),
            )
            if converted:
                cards.append(converted)
            else:
                blocked += 1
        page_count = result.get("nbPages")
        if type(page_count) is int and page + 1 < min(page_count, 500):
            next_cursor = f"{year}:{page + 1}"
        elif year > 2007:
            next_cursor = f"{year - 1}:0"
    elif request.source == "github":
        page = int(request.cursor or "1")
        if not 1 <= page <= 80:
            raise ValueError("Invalid GitHub cursor")
        params = urlencode({"q": f"topic:{request.niche} is:public", "sort": "stars",
                            "order": "desc", "page": page, "per_page": request.limit})
        result = load(f"/search/repositories?{params}", None)
        if not isinstance(result, dict) or not isinstance(result.get("items"), list):
            raise ValueError("Invalid GitHub search result")
        for record in result["items"][:request.limit]:
            if not isinstance(record, dict) or record.get("private") is not False:
                continue
            topics = [topic for topic in record.get("topics", []) if isinstance(topic, str)
                      and re.fullmatch(r"[a-z0-9-]{2,40}", topic)]
            converted = card(request, record.get("name"), record.get("description"), record.get("html_url"),
                             str(record.get("created_at", ""))[:10], tags=topics[:30])
            if converted:
                cards.append(converted)
            else:
                blocked += 1
        max_records = min(int(result.get("total_count", 0)), 1000)
        next_cursor = str(page + 1) if page < 80 and page * request.limit < max_records else None
    else:
        payload = json.dumps({"query": PRODUCT_HUNT_POSTS, "variables": {
            "first": request.limit, "after": request.cursor,
        }})
        result = load("/v2/api/graphql", payload)
        if not isinstance(result, dict) or result.get("errors"):
            raise ValueError("Product Hunt rejected the public query")
        posts = result["data"]["posts"]
        for edge in posts["edges"][:request.limit]:
            record = edge["node"]
            published_str = str(record.get("createdAt") or "")[:10]
            converted = card(request, record.get("name"),
                             " ".join(str(record.get(field) or "") for field in ("tagline", "description")),
                             record.get("url"), published_str)
            if converted:
                cards.append(converted)
            else:
                blocked += 1
        if posts["pageInfo"]["hasNextPage"]:
            next_cursor = posts["pageInfo"]["endCursor"]
    return FetchResult(source=request.source, cards=cards, next_cursor=next_cursor, blocked=blocked)
