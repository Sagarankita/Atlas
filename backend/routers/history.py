"""GET /api/history — recently-built graphs."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter

from ..db import neo4j_client, redis_client
from ..models.schemas import HistoryItem, HistoryResponse
from ..services.entity_resolver import slugify

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/history", response_model=HistoryResponse)
async def history() -> HistoryResponse:
    items: list[HistoryItem] = []

    # Prefer Neo4j if available.
    rows = await neo4j_client.run_query(
        """
        MATCH (c:Company {tier: 0})
        OPTIONAL MATCH (c)<-[r:TRADES_WITH]-(s:Company)
        WITH c, count(r) AS edge_count, collect(DISTINCT s.country_code) AS ccs
        RETURN c.name AS name,
               c.graph_slug AS slug,
               c.updated_at AS updated_at,
               c.hs_codes AS hs_codes,
               edge_count,
               size(ccs) AS country_count
        ORDER BY updated_at DESC
        LIMIT 10
        """,
    )
    for r in rows or []:
        items.append(
            HistoryItem(
                company_name=r.get("name") or "",
                company_slug=r.get("slug") or slugify(r.get("name") or ""),
                searched_at=r.get("updated_at") or datetime.now(timezone.utc),
                node_count=int(r.get("edge_count") or 0) + 1,  # edges + anchor
                edge_count=int(r.get("edge_count") or 0),
                anchor_hs6_codes=list(r.get("hs_codes") or []),
                countries_count=int(r.get("country_count") or 0),
            )
        )

    # If Neo4j empty or unavailable, derive history from Redis graph snapshots.
    if not items:
        for slug in ("apple-inc", "tesla", "samsung-electronics"):
            cached = await redis_client.cache_get(f"graph:{slug}")
            if not cached:
                continue
            nodes = cached.get("nodes", [])
            anchor = next((n for n in nodes if n.get("tier") == 0), None)
            if not anchor:
                continue
            countries = {n.get("country_code") for n in nodes if n.get("country_code")}
            items.append(
                HistoryItem(
                    company_name=anchor.get("normalized_name", slug),
                    company_slug=slug,
                    searched_at=datetime.fromisoformat(
                        cached.get("last_updated")
                    ) if cached.get("last_updated") else datetime.now(timezone.utc),
                    node_count=len(nodes),
                    edge_count=len(cached.get("edges", [])),
                    anchor_hs6_codes=list(anchor.get("hs_codes") or []),
                    countries_count=len(countries),
                )
            )

    return HistoryResponse(history=items)
