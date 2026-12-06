"""Persistent evidence store and deterministic hybrid retrieval."""

import json
import re
import unicodedata
from collections import Counter
from datetime import date
from hashlib import blake2b, sha256
from math import log, sqrt
from pathlib import Path
from typing import Any, Self

from pydantic import Field, model_validator

from services.contracts import Contract, Evidence, IdeaCard
from services.evidence_urls import canonical_url
from services.profile.repository import Database

TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
CHUNK_SIZE = 70
INDEX_VERSION = "hashed-word-trigram@v1"
INDEX_LOCK = 4032006
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS cards (
        id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL UNIQUE
    )""",
    """CREATE TABLE IF NOT EXISTS card_sources (
        url_key TEXT PRIMARY KEY, card_id TEXT NOT NULL REFERENCES cards(id), data TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS chunks (
        id TEXT PRIMARY KEY, url_key TEXT NOT NULL REFERENCES card_sources(url_key),
        quote TEXT NOT NULL, tokens TEXT NOT NULL, vector TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS chunks_by_source ON chunks(url_key)",
    """CREATE TABLE IF NOT EXISTS index_metadata (
        id INTEGER PRIMARY KEY, revision INTEGER NOT NULL
    )""",
    "INSERT INTO index_metadata VALUES (1, 0) ON CONFLICT(id) DO NOTHING",
)


def terms(text: str) -> list[str]:
    return TOKEN.findall(unicodedata.normalize("NFKC", text).casefold())


def vector(tokens: list[str]) -> dict[str, float]:
    buckets: Counter[str] = Counter()
    for token in tokens:
        grams = [token] + [f"^{token}$"[index:index + 3] for index in range(len(token))]
        for gram in grams:
            digest = blake2b(gram.encode(), digest_size=2).digest()
            bucket = int.from_bytes(digest, "big") % 4096
            weight = 2 if gram == token else 1
            buckets[str(bucket)] += weight if digest[0] % 2 else -weight
    length = sqrt(sum(value ** 2 for value in buckets.values()))
    return {bucket: weight / length for bucket, weight in buckets.items() if weight} if length else {}


def digest(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()[:24]


class SearchQuery(Contract):
    query: str = Field(min_length=1, max_length=3500)
    sources: set[str] = Field(default_factory=set, max_length=3)
    niches: set[str] = Field(default_factory=set, max_length=20)
    since: date | None = None
    until: date | None = None
    limit: int = Field(default=8, ge=1, le=30)

    @model_validator(mode="after")
    def check_date_range(self) -> Self:
        if self.since and self.until and self.since > self.until:
            raise ValueError("Search start date must be on or before the end date")
        return self


class SearchHit(Contract):
    evidence: Evidence
    score: float


class Coverage(Contract):
    cards: int
    sources: dict[str, int]
    niches: dict[str, int]
    last_fetched: date | None
    index_version: str = INDEX_VERSION


class ImportResult(Contract):
    added: int
    updated: int
    deduplicated: int
    coverage: Coverage


class Index:
    def __init__(self, location: str | Path):
        self.database = Database(str(location))

    def lock_writes(self, db: Any) -> None:
        if self.database.postgres:
            db.execute("SELECT pg_advisory_xact_lock(%s)", (INDEX_LOCK,))
        else:
            db.execute("BEGIN IMMEDIATE")

    def initialize(self) -> None:
        with self.database.connection() as db:
            self.lock_writes(db)
            for statement in SCHEMA:
                db.execute(statement)

    def ingest(self, cards: list[IdeaCard]) -> ImportResult:
        added = updated = deduplicated = 0
        with self.database.connection() as db:
            self.lock_writes(db)
            execute = self.database.execute
            for card in cards:
                url_key = canonical_url(str(card.url))
                origin = canonical_url(str(card.origin_url or card.url))
                fingerprint = digest(" ".join(terms(f"{card.name} {card.summary} {card.text}")))
                existing = execute(db, "SELECT card_id FROM card_sources WHERE url_key = ?", (url_key,)).fetchone()
                duplicate = execute(db, "SELECT id FROM cards WHERE fingerprint = ?", (fingerprint,)).fetchone()
                if existing:
                    card_id = existing[0]
                    updated += 1
                elif duplicate:
                    card_id = duplicate[0]
                    deduplicated += 1
                else:
                    card_id = "card_" + digest(origin)
                    created = execute(db,
                        "INSERT INTO cards VALUES (?, ?) ON CONFLICT(id) DO NOTHING", (card_id, fingerprint),
                    ).rowcount
                    added += created
                    deduplicated += 1 - created
                card = card.model_copy(update={"id": card_id})
                execute(db, """
                    INSERT INTO card_sources VALUES (?, ?, ?)
                    ON CONFLICT(url_key) DO UPDATE SET data = excluded.data
                """, (url_key, card_id, card.model_dump_json()))
                execute(db, "DELETE FROM chunks WHERE url_key = ?", (url_key,))
                words = f"{card.summary} {card.text}".split()
                for offset in range(0, len(words), CHUNK_SIZE):
                    quote = " ".join(words[offset:offset + CHUNK_SIZE])[:4000]
                    tokens = terms(f"{card.name} {quote} {' '.join(card.niche_tags)}")
                    evidence_id = f"{card_id}#c{digest(f'{url_key} {quote}')}"
                    execute(db, "INSERT INTO chunks VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING", (
                        evidence_id, url_key, quote, json.dumps(tokens), json.dumps(vector(tokens)),
                    ))
            if cards:
                db.execute("UPDATE index_metadata SET revision = revision + 1 WHERE id = 1")
        return ImportResult(added=added, updated=updated, deduplicated=deduplicated, coverage=self.coverage())

    def revision(self) -> str:
        with self.database.connection() as db:
            value = db.execute("SELECT revision FROM index_metadata WHERE id = 1").fetchone()[0]
        backend = "postgres" if self.database.postgres else "sqlite"
        return f"{INDEX_VERSION}:{backend}:{value}"

    def coverage(self) -> Coverage:
        with self.database.connection() as db:
            rows = db.execute("SELECT data FROM card_sources").fetchall()
        cards = [IdeaCard.model_validate_json(row[0]) for row in rows]
        source_pairs = {(card.id, card.source) for card in cards}
        niche_pairs = {(card.id, tag.casefold()) for card in cards for tag in card.niche_tags}
        return Coverage(
            cards=len({card.id for card in cards}), sources=Counter(source for _, source in source_pairs),
            niches=Counter(tag for _, tag in niche_pairs),
            last_fetched=max((card.fetched_at for card in cards), default=None),
        )

    def source_card_ids(self) -> dict[str, str]:
        with self.database.connection() as db:
            rows = db.execute("SELECT url_key, card_id FROM card_sources").fetchall()
        return dict(rows)

    def search(self, query: SearchQuery) -> list[SearchHit]:
        query_terms = terms(query.query)
        if not query_terms:
            return []
        keywords = set(query_terms)
        niches = {niche.casefold() for niche in query.niches}
        target = vector(query_terms)
        with self.database.connection() as db:
            rows = db.execute("""
                SELECT s.data, c.id, c.quote, c.tokens, c.vector FROM chunks c
                JOIN card_sources s ON c.url_key = s.url_key
            """).fetchall()
        candidates = []
        for card_json, evidence_id, quote, token_json, vector_json in rows:
            card = IdeaCard.model_validate_json(card_json)
            if query.sources and card.source not in query.sources:
                continue
            if niches and not niches.intersection(tag.casefold() for tag in card.niche_tags):
                continue
            if query.since and (card.published_at is None or card.published_at < query.since):
                continue
            if query.until and (card.published_at is None or card.published_at > query.until):
                continue
            tokens = json.loads(token_json)
            candidates.append((card, evidence_id, quote, Counter(tokens), len(tokens), json.loads(vector_json)))
        if not candidates:
            return []
        total = len(candidates)
        average_length = max(1.0, sum(row[4] for row in candidates) / total)
        frequency = Counter(token for row in candidates for token in keywords.intersection(row[3]))
        inverse_frequency = {
            token: log(1 + (total - count + 0.5) / (count + 0.5))
            for token, count in frequency.items()
        }
        lexical = {}
        dense = {}
        for _, identifier, _, counts, length, embedding in candidates:
            score = sum(
                inverse_frequency[token] * counts[token] * 2.2
                / (counts[token] + 1.2 * (0.25 + 0.75 * length / average_length))
                for token in keywords.intersection(counts)
            )
            similarity = sum(weight * embedding.get(bucket, 0.0) for bucket, weight in target.items())
            if score > 0:
                lexical[identifier] = score
            if similarity >= 0.12:
                dense[identifier] = similarity
        pool = max(30, query.limit * 3)
        ranks = {
            identifier: 1 / (4 + index)
            for index, identifier in enumerate(sorted(lexical, key=lambda key: (-lexical[key], key))[:pool])
        }
        for index, identifier in enumerate(sorted(dense, key=lambda key: (-dense[key], key))[:pool]):
            ranks[identifier] = ranks.get(identifier, 0.0) + 0.7 / (4 + index)
        hits: dict[str, SearchHit] = {}
        for card, identifier, quote, counts, _, _ in candidates:
            if identifier not in ranks:
                continue
            coverage = len(keywords.intersection(counts)) / len(keywords)
            match = " ".join(query_terms) in " ".join(terms(f"{card.name} {quote}"))
            score = ranks[identifier] + 0.15 * coverage + 0.15 * match
            if card.id is None:
                raise ValueError("Indexed card is missing its stable identifier")
            hit = SearchHit(score=score, evidence=Evidence(
                evidence_id=identifier, card_id=card.id, quote=quote, source=card.source,
                url=card.url, origin_id=card.id, published_at=card.published_at, niche_tags=card.niche_tags,
            ))
            previous = hits.get(card.id)
            if previous is None or (-hit.score, identifier) < (-previous.score, previous.evidence.evidence_id):
                hits[card.id] = hit
        return sorted(hits.values(), key=lambda hit: (-hit.score, hit.evidence.evidence_id))[:query.limit]
