"""Company name deduplication using rapidfuzz.

`resolve_entity` checks Neo4j (if available) for an existing company with a
similar name in the same country. A token_sort_ratio > 85 is considered a
match. Returns `{id, canonical_name}` on match, else `None`.
"""
from __future__ import annotations

import logging
import re
from typing import Any

from rapidfuzz import fuzz

from ..db import neo4j_client

logger = logging.getLogger(__name__)

_MATCH_THRESHOLD = 85


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return s or "company"


async def resolve_entity(
    name: str,
    country_code: str | None = None,
) -> dict[str, Any] | None:
    """Return an existing canonical company record if one matches closely."""
    if not name:
        return None

    cypher = (
        "MATCH (c:Company) "
        "WHERE ($cc IS NULL OR c.country_code = $cc) "
        "RETURN c.id AS id, c.name AS name, c.country_code AS country_code "
        "LIMIT 500"
    )
    rows = await neo4j_client.run_query(cypher, {"cc": country_code})
    if not rows:
        return None

    best: tuple[int, dict[str, Any]] | None = None
    for row in rows:
        other = row.get("name") or ""
        score = int(fuzz.token_sort_ratio(name, other))
        if best is None or score > best[0]:
            best = (score, row)

    if best and best[0] >= _MATCH_THRESHOLD:
        logger.info(
            "Entity resolver matched '%s' → '%s' (score=%d)",
            name, best[1].get("name"), best[0],
        )
        return {
            "id": best[1].get("id"),
            "canonical_name": best[1].get("name"),
            "score": best[0],
        }
    return None


def local_dedupe(names: list[str]) -> dict[str, str]:
    """In-memory dedupe helper: map input names → canonical representative.

    Useful during a single traversal run where we don't want to hit Neo4j.
    """
    canon: dict[str, str] = {}
    seen: list[str] = []
    for n in names:
        n_norm = (n or "").strip()
        if not n_norm:
            continue
        match = None
        for s in seen:
            if fuzz.token_sort_ratio(n_norm, s) >= _MATCH_THRESHOLD:
                match = s
                break
        if match is None:
            seen.append(n_norm)
            canon[n_norm] = n_norm
        else:
            canon[n_norm] = match
    return canon
