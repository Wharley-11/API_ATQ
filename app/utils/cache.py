from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import OrderedDict
from typing import Awaitable, Protocol, cast

from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = logging.getLogger("atq_api.cache")


class CacheStore(Protocol):
    async def get_json(self, key: str) -> object | None: ...

    async def set_json(self, key: str, value: object, ttl: int, *, tags: tuple[str, ...] = ()) -> None: ...

    async def invalidate_tag(self, tag: str) -> None: ...

    async def close(self) -> None: ...


class MemoryCache:
    def __init__(self, max_entries: int = 2048) -> None:
        self._entries: OrderedDict[str, tuple[float, str, tuple[str, ...]]] = OrderedDict()
        self._tag_keys: dict[str, set[str]] = {}
        self._max_entries = max_entries
        self._lock = asyncio.Lock()

    async def get_json(self, key: str) -> object | None:
        async with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            expires_at, serialized, _ = entry
            if expires_at <= time.monotonic():
                self._remove(key)
                return None
            self._entries.move_to_end(key)
        return json.loads(serialized)

    async def set_json(self, key: str, value: object, ttl: int, *, tags: tuple[str, ...] = ()) -> None:
        serialized = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
        async with self._lock:
            self._remove(key)
            self._entries[key] = (time.monotonic() + ttl, serialized, tags)
            for tag in tags:
                self._tag_keys.setdefault(tag, set()).add(key)
            while len(self._entries) > self._max_entries:
                oldest_key = next(iter(self._entries))
                self._remove(oldest_key)

    async def invalidate_tag(self, tag: str) -> None:
        async with self._lock:
            for key in self._tag_keys.pop(tag, set()):
                self._remove(key)

    async def close(self) -> None:
        return None

    def _remove(self, key: str) -> None:
        entry = self._entries.pop(key, None)
        if entry is None:
            return
        for tag in entry[2]:
            keys = self._tag_keys.get(tag)
            if keys is not None:
                keys.discard(key)
                if not keys:
                    self._tag_keys.pop(tag, None)


class RedisCache:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def get_json(self, key: str) -> object | None:
        try:
            serialized = await self._redis.get(key)
        except RedisError:
            logger.warning("Redis cache read failed; using the database", exc_info=True)
            return None
        if serialized is None:
            return None
        try:
            return json.loads(serialized)
        except json.JSONDecodeError:
            logger.error("Discarding invalid JSON cache entry: %s", key)
            await self._delete(key)
            return None

    async def set_json(self, key: str, value: object, ttl: int, *, tags: tuple[str, ...] = ()) -> None:
        serialized = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
        try:
            async with self._redis.pipeline(transaction=False) as pipeline:
                pipeline.set(key, serialized, ex=ttl)
                for tag in tags:
                    tag_key = self._tag_key(tag)
                    pipeline.sadd(tag_key, key)
                    pipeline.expire(tag_key, ttl + 60)
                await pipeline.execute()
        except RedisError:
            logger.warning("Redis cache write failed; serving the database response", exc_info=True)

    async def invalidate_tag(self, tag: str) -> None:
        tag_key = self._tag_key(tag)
        try:
            await cast(
                Awaitable[int],
                self._redis.eval(
                    """
                    local keys = redis.call('SMEMBERS', KEYS[1])
                    for _, key in ipairs(keys) do
                        redis.call('DEL', key)
                    end
                    redis.call('DEL', KEYS[1])
                    return #keys
                    """,
                    1,
                    tag_key,
                ),
            )
        except RedisError:
            logger.warning("Redis cache invalidation failed for tag %s", tag, exc_info=True)

    async def close(self) -> None:
        await self._redis.aclose()

    async def _delete(self, key: str) -> None:
        try:
            await self._redis.delete(key)
        except RedisError:
            logger.warning("Redis cache cleanup failed for key %s", key, exc_info=True)

    @staticmethod
    def _tag_key(tag: str) -> str:
        return f"atq:cache:tag:{tag}"


class DisabledCache:
    async def get_json(self, key: str) -> object | None:
        return None

    async def set_json(self, key: str, value: object, ttl: int, *, tags: tuple[str, ...] = ()) -> None:
        return None

    async def invalidate_tag(self, tag: str) -> None:
        return None

    async def close(self) -> None:
        return None


def create_cache(redis_url: str, environment: str) -> CacheStore:
    if redis_url:
        redis = Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
            health_check_interval=30,
        )
        return RedisCache(redis)
    if environment.lower() != "production":
        return MemoryCache()
    logger.warning(
        "REDIS_URL is unset in production; response caching is disabled and rate limits are process-local"
    )
    return DisabledCache()
