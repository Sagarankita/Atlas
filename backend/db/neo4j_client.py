"""Async Neo4j driver singleton with graceful degradation.

If Neo4j is unreachable at startup the backend continues to run; every
`run_query` call will then log a warning and return `[]` so the traversal
stream can still serve mock-built graphs end-to-end.
"""
from __future__ import annotations

import logging
from typing import Any

from neo4j import AsyncDriver, AsyncGraphDatabase

from ..config import settings

logger = logging.getLogger(__name__)

_driver: AsyncDriver | None = None
_available: bool = False

_INDEXES = [
    "CREATE INDEX company_name IF NOT EXISTS FOR (c:Company) ON (c.name)",
    "CREATE INDEX company_id IF NOT EXISTS FOR (c:Company) ON (c.id)",
    "CREATE INDEX company_slug IF NOT EXISTS FOR (c:Company) ON (c.graph_slug)",
]


def is_available() -> bool:
    return _available


async def connect() -> None:
    """Initialise the driver and create indexes. Never raises."""
    global _driver, _available
    if _driver is not None:
        return
    try:
        _driver = AsyncGraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
        )
        await _driver.verify_connectivity()
        _available = True
        logger.info("Neo4j connected at %s", settings.NEO4J_URI)
        for stmt in _INDEXES:
            try:
                async with _driver.session() as session:
                    await session.run(stmt)
            except Exception as exc:  # pragma: no cover
                logger.warning("Neo4j index creation failed (%s): %s", stmt, exc)
    except Exception as exc:
        _available = False
        logger.warning(
            "Neo4j unavailable at %s (%s) — continuing without persistence.",
            settings.NEO4J_URI,
            exc,
        )


async def close() -> None:
    global _driver, _available
    if _driver is not None:
        try:
            await _driver.close()
        except Exception as exc:  # pragma: no cover
            logger.warning("Neo4j close error: %s", exc)
    _driver = None
    _available = False


async def run_query(
    cypher: str,
    params: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Execute a Cypher query and return records as dicts. Never raises."""
    if not _available or _driver is None:
        return []
    try:
        async with _driver.session() as session:
            result = await session.run(cypher, params or {})
            records = [record.data() async for record in result]
            return records
    except Exception as exc:
        logger.warning("Neo4j query failed: %s | %s", cypher[:80], exc)
        return []


async def run_write(cypher: str, params: dict[str, Any] | None = None) -> None:
    """Fire-and-forget write. Logs + swallows any error."""
    if not _available or _driver is None:
        return
    try:
        async with _driver.session() as session:
            await session.run(cypher, params or {})
    except Exception as exc:
        logger.warning("Neo4j write failed: %s | %s", cypher[:80], exc)
