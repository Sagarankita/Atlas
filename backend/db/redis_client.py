"""Async Redis client singleton with JSON serde + graceful degradation.

When Redis is unreachable or the URL is blank, falls back to a simple
in-memory dict with TTL. This keeps dev mode (no infra) functional —
traversed graphs persist across requests within the same uvicorn process.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any

import redis.asyncio as aioredis

from ..config import settings

logger = logging.getLogger(__name__)

_client: aioredis.Redis | None = None
_available: bool = False

# In-memory fallback: {key: (expires_at_epoch, json_string)}
_MEMORY: dict[str, tuple[float, str]] = {}


def is_available() -> bool:
    """True when a real Redis instance is connected.

    (In-memory fallback still works when this returns False.)
    """
    return _available


async def connect() -> None:
    global _client, _available
    if _client is not None:
        return
    url = (settings.REDIS_URL or "").strip()
    if not url:
        logger.warning("REDIS_URL is empty — using in-memory cache only.")
        _available = False
        return
    try:
        _client = aioredis.from_url(url, encoding="utf-8", decode_responses=True)
        await _client.ping()
        _available = True
        logger.info("Redis connected at %s", url)
    except Exception as exc:
        _available = False
        _client = None
        logger.warning(
            "Redis unavailable at %s (%s) — falling back to in-memory cache.",
            url, exc,
        )


async def close() -> None:
    global _client, _available
    if _client is not None:
        try:
            await _client.aclose()
        except Exception as exc:  # pragma: no cover
            logger.warning("Redis close error: %s", exc)
    _client = None
    _available = False
    _MEMORY.clear()


# ---------- In-memory helpers ----------

def _mem_get(key: str) -> Any | None:
    entry = _MEMORY.get(key)
    if entry is None:
        return None
    expires_at, raw = entry
    if expires_at and expires_at < time.time():
        _MEMORY.pop(key, None)
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


def _mem_set(key: str, value: Any, ttl: int) -> None:
    try:
        _MEMORY[key] = (time.time() + ttl, json.dumps(value, default=str))
    except Exception as exc:
        logger.warning("In-memory cache SET failed for %s: %s", key, exc)


# ---------- Public API ----------

async def cache_get(key: str) -> Any | None:
    if _available and _client is not None:
        try:
            raw = await _client.get(key)
            if raw is not None:
                return json.loads(raw)
        except Exception as exc:
            logger.warning("Redis GET failed for %s: %s", key, exc)
    return _mem_get(key)


async def cache_set(key: str, value: Any, ttl: int = 3600) -> None:
    # Always populate the in-memory cache — cheap, and survives Redis hiccups.
    _mem_set(key, value, ttl)
    if _available and _client is not None:
        try:
            await _client.set(key, json.dumps(value, default=str), ex=ttl)
        except Exception as exc:
            logger.warning("Redis SET failed for %s: %s", key, exc)


async def cache_delete(key: str) -> None:
    _MEMORY.pop(key, None)
    if _available and _client is not None:
        try:
            await _client.delete(key)
        except Exception as exc:
            logger.warning("Redis DEL failed for %s: %s", key, exc)
