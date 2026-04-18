"""POST /api/search — resolve a company and return its HSN profile."""
from __future__ import annotations

import logging

from fastapi import APIRouter

from ..db import neo4j_client, redis_client
from ..models.schemas import HsnRow, SearchRequest, SearchResponse
from ..services.entity_resolver import slugify
from ..services.trade_data import coords_for, get_company_hsn_codes

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/search", response_model=SearchResponse)
async def search_company(payload: SearchRequest) -> SearchResponse:
    company_name = payload.company_name.strip()
    slug = slugify(company_name)
    cache_key = f"search:{slug}"

    cached = await redis_client.cache_get(cache_key)
    if cached:
        logger.info("Cache hit: /api/search slug=%s", slug)
        return SearchResponse(**cached)

    # Resolve anchor country from gazetteer (needed for real import data)
    anchor_coords = coords_for(company_name)
    anchor_iso2 = anchor_coords.get("country_code", "")
    if anchor_iso2 in ("UN", "XX", "", None):
        anchor_iso2 = "US"  # Default to US for unknown companies

    logger.info(
        "[search] company=%r anchor_country=%s", company_name, anchor_iso2
    )

    # Fetch HSN catalogue enriched with real import data for anchor country
    hsn_raw = await get_company_hsn_codes(company_name, anchor_iso2=anchor_iso2)
    hsn_rows = [HsnRow(**row) for row in hsn_raw]

    # Check Neo4j for an existing graph under this slug (best-effort).
    rows = await neo4j_client.run_query(
        "MATCH (c:Company {graph_slug: $slug, tier: 0}) RETURN c.name AS name LIMIT 1",
        {"slug": slug},
    )
    resolved_name = rows[0]["name"] if rows else company_name

    response = SearchResponse(
        company_name=company_name,
        resolved_name=resolved_name,
        slug=slug,
        hsn_codes=hsn_rows,
        anchor_country=anchor_iso2,
    )

    await redis_client.cache_set(
        cache_key, response.model_dump(), ttl=1800,
    )
    return response
