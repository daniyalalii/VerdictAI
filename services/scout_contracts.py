from typing import Literal

from pydantic import Field

from services.contracts import Contract, IdeaCard

Source = Literal["hackernews", "github", "producthunt"]


class FetchRequest(Contract):
    source: Source
    limit: int = Field(default=10, ge=1, le=12)
    niche: str = Field(default="devtools", pattern=r"^[a-z0-9-]{2,40}$")
    cursor: str | None = Field(default=None, max_length=250)


class FetchResult(Contract):
    source: Source
    cards: list[IdeaCard] = Field(max_length=12)
    next_cursor: str | None = None
    blocked: int = 0
    error: str | None = None
    cache_hit: bool = False
