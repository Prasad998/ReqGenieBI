"""
response_cache.py
------------------
Cache abstraction used to avoid repeating retrieval (and, in production,
LLM) calls for repeated/similar queries. Tries Redis (via REDIS_URL env
var) first; falls back to an in-memory TTL cache when Redis isn't
configured or unreachable -- which is what actually ran in this sandbox
(no Redis server, no network to install `redis`).

Only add Redis where it solves a measured problem (per the project spec):
see cache_benchmark.py for the actual measured before/after numbers this
produced on the DWH retrieval path.
"""
import os
import time
import json
import hashlib
import logging
from typing import Optional, Any

logger = logging.getLogger("response_cache")


class InMemoryTTLCache:
    """Dependency-free fallback. Not shared across processes -- fine for a
    single-worker dev/demo deployment; use Redis for multi-worker/production."""

    def __init__(self):
        self._store = {}
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Optional[Any]:
        item = self._store.get(key)
        if item is None:
            self.misses += 1
            return None
        value, expires_at = item
        if expires_at is not None and time.time() > expires_at:
            del self._store[key]
            self.misses += 1
            return None
        self.hits += 1
        return value

    def set(self, key: str, value: Any, ttl: Optional[float] = None):
        expires_at = (time.time() + ttl) if ttl else None
        self._store[key] = (value, expires_at)

    def delete(self, key: str):
        self._store.pop(key, None)

    def stats(self):
        total = self.hits + self.misses
        return {"hits": self.hits, "misses": self.misses,
                "hit_rate": round(self.hits / total, 4) if total else None}


class RedisCacheAdapter:
    def __init__(self, client):
        self.client = client
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Optional[Any]:
        raw = self.client.get(key)
        if raw is None:
            self.misses += 1
            return None
        self.hits += 1
        return json.loads(raw)

    def set(self, key: str, value: Any, ttl: Optional[float] = None):
        raw = json.dumps(value)
        if ttl:
            self.client.setex(key, int(ttl), raw)
        else:
            self.client.set(key, raw)

    def delete(self, key: str):
        self.client.delete(key)

    def stats(self):
        total = self.hits + self.misses
        return {"hits": self.hits, "misses": self.misses,
                "hit_rate": round(self.hits / total, 4) if total else None}


def get_cache_backend():
    redis_url = os.getenv("REDIS_URL")
    if redis_url:
        try:
            import redis
            client = redis.from_url(redis_url)
            client.ping()
            logger.info("Using Redis cache backend.")
            return RedisCacheAdapter(client)
        except Exception as e:
            logger.info(f"Redis unavailable ({e}); falling back to in-memory cache.")
    return InMemoryTTLCache()


def cache_key(*parts) -> str:
    raw = "||".join(str(p) for p in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def cached_similarity_search(store, query: str, k: int, cache, ttl: float = 300):
    """Wraps store.similarity_search() with caching. Returned objects are
    plain dicts (not RetrievedDoc) since they may have round-tripped
    through JSON via the Redis backend."""
    key = cache_key("simsearch", query, k)
    cached = cache.get(key)
    if cached is not None:
        return cached
    results = store.similarity_search(query, k=k)
    serializable = [{"page_content": r.page_content, "metadata": r.metadata, "score": r.score} for r in results]
    cache.set(key, serializable, ttl=ttl)
    return serializable
