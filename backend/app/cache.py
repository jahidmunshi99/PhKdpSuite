import hashlib
import json
from typing import Any

import redis

from app.config import get_settings

_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(get_settings().redis_url, decode_responses=True)
    return _client


def set_redis(client: redis.Redis) -> None:
    """Swap the client (used by tests)."""
    global _client
    _client = client


def make_key(kind: str, marketplace: str, value: str) -> str:
    digest = hashlib.sha1(value.strip().lower().encode("utf-8")).hexdigest()
    return f"kdp:{kind}:{marketplace.upper()}:{digest}"


def cache_get(key: str) -> Any | None:
    raw = get_redis().get(key)
    return json.loads(raw) if raw else None


def cache_set(key: str, value: Any, ttl: int) -> None:
    get_redis().set(key, json.dumps(value, default=str), ex=ttl)
