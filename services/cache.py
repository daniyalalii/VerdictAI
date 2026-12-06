import json
from hashlib import sha256
from importlib import import_module


def content_key(namespace: str, value: object) -> str:
    normalized = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return f"verdictai:{namespace}:{sha256(normalized.encode()).hexdigest()}"


class Cache:
    def __init__(self, url: str | None):
        self.backend = None
        self.redis_error: type[Exception] = OSError
        if url:
            driver = import_module("redis")
            self.backend = driver.Redis.from_url(url, socket_timeout=0.8, socket_connect_timeout=0.8)
            self.redis_error = driver.RedisError

    def get(self, key: str) -> bytes | None:
        if self.backend is None:
            return None
        try:
            payload = self.backend.get(key)
            return payload if isinstance(payload, bytes) else None
        except self.redis_error:
            return None

    def put(self, key: str, content: str, ttl: int) -> None:
        if self.backend is not None:
            try:
                self.backend.setex(key, ttl, content)
            except self.redis_error:
                pass
