"""Country-level supply-chain traversal with SSE streaming.

NO MOCK DATA. Every tier past the anchor comes from UN Comtrade.

Model:
    tier 0 = anchor company (known HQ country via gazetteer)
    tier N = top partner *countries* that export into the parent country
             for an HS6 code accepted by the BOM filter

Cycle detection: `visited_hs` is threaded through the recursion so the
same HS6 never reappears on a single path. Sibling branches get an
independent set via the `|` operator (never `.add()`).
"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, AsyncGenerator

from ..config import settings
from ..db import neo4j_client, redis_client
from . import bom_filter, trade_data
from .entity_resolver import slugify
from .hsn_normalizer import (
    build_edge_metadata,
    normalize_to_hs6,
)

logger = logging.getLogger(__name__)


# ---------- SSE helpers ----------

def _sse(event_type: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, default=str)
    return f"event: {event_type}\ndata: {payload}\n\n"


def _ping() -> str:
    """SSE comment/keep-alive to prevent browser connection timeout."""
    return ": ping\n\n"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _country_node_id(iso2: str) -> str:
    return f"node:country:{(iso2 or 'xx').lower()}"


def _company_node_id(name: str) -> str:
    return f"node:{slugify(name)}"


def _edge_id(source_id: str, target_id: str, hs6: str) -> str:
    return f"e:{source_id}->{target_id}:{hs6}"


# ---------- Neo4j fire-and-forget upserts ----------

async def _upsert_node(node: dict[str, Any]) -> None:
    await neo4j_client.run_write(
        """
        MERGE (c:Company {id: $id})
        SET c += $props, c.updated_at = datetime()
        """,
        {"id": node["id"], "props": node},
    )


async def _upsert_edge(edge: dict[str, Any], slug: str) -> None:
    await neo4j_client.run_write(
        """
        MATCH (s:Company {id: $source_id})
        MATCH (t:Company {id: $target_id})
        MERGE (s)-[r:TRADES_WITH {id: $id}]->(t)
        SET r += $props, r.graph_slug = $slug, r.updated_at = datetime()
        """,
        {
            "source_id": edge["source_id"],
            "target_id": edge["target_id"],
            "id": edge["id"],
            "props": edge,
            "slug": slug,
        },
    )


# ---------- BOM candidate pool ----------

_MAX_UPSTREAM_HS_PER_TIER = 3


def _upstream_candidate_hs_list(product_hs6: str) -> list[str]:
    """Return a list of catalogued HS6 codes in the allowed upstream chapters.

    Draws from ``bom_rules.json`` + the WCO HS6 description catalogue
    already loaded inside ``bom_filter``. No network calls.
    """
    chap = product_hs6[:2]
    allowed_chapters = bom_filter._BOM_RULES.get(chap)
    all_codes = list(bom_filter._DESCRIPTIONS.keys())
    if not allowed_chapters:
        return all_codes
    return [c for c in all_codes if c[:2] in allowed_chapters and c != product_hs6]


# ---------- Main generator ----------

async def traverse(
    company_name: str,
    hs6_codes: list[str],
    max_depth: int,
) -> AsyncGenerator[str, None]:
    """Async generator yielding SSE strings for a full traversal run.

    Args are normalised to sane bounds. The function never raises — any
    terminal failure is emitted as an SSE ``error`` event.
    """
    max_depth = max(1, min(int(max_depth or 2), settings.MAX_TRAVERSAL_DEPTH))
    hs6_codes = [normalize_to_hs6(c) for c in (hs6_codes or []) if c]
    slug = slugify(company_name)

    totals = {"nodes": 0, "edges": 0, "pruned": 0}
    all_nodes: dict[str, dict[str, Any]] = {}
    all_edges: list[dict[str, Any]] = []

    try:
        # ---- normalising log ----
        yield _sse("log", {
            "timestamp": _now_iso(),
            "tier": 0,
            "company": company_name,
            "action": "normalizing",
            "hs6": hs6_codes[0] if hs6_codes else "",
            "reason": "resolving company identity",
            "bom_score": None,
        })
        await asyncio.sleep(0.05)

        # ---- cache short-circuit ----
        cached_graph = await redis_client.cache_get(f"graph:{slug}")
        if cached_graph:
            yield _sse("log", {
                "timestamp": _now_iso(),
                "tier": 0,
                "company": company_name,
                "action": "cached",
                "hs6": "",
                "reason": "serving cached graph",
                "bom_score": None,
            })
            for node in cached_graph.get("nodes", []):
                all_nodes[node["id"]] = node
            all_edges = list(cached_graph.get("edges", []))
            yield _sse("graph_update", {
                "new_nodes": list(all_nodes.values()),
                "new_edges": all_edges,
            })
            yield _sse("complete", {
                "message": "cache_hit",
                "total_nodes": len(all_nodes),
                "total_edges": len(all_edges),
                "pruned_count": 0,
            })
            return

        # ---- anchor node ----
        anchor_coords = trade_data.coords_for(company_name)
        anchor_iso2 = anchor_coords["country_code"]
        if anchor_iso2 in ("UN", "XX", ""):
            yield _sse("log", {
                "timestamp": _now_iso(), "tier": 0, "company": company_name,
                "action": "pruned", "hs6": "",
                "reason": "unknown_company_country",
                "bom_score": None,
            })
            yield _sse("error", {
                "message": (
                    f"Company '{company_name}' is not in the coordinate gazetteer; "
                    "without a country we cannot query Comtrade."
                ),
            })
            return

        anchor = {
            "id": _company_node_id(company_name),
            "raw_name": company_name,
            "normalized_name": company_name,
            "country_code": anchor_iso2,
            "country_name": anchor_coords["country_name"],
            "lat": anchor_coords["lat"],
            "lng": anchor_coords["lng"],
            "tier": 0,
            "hs_codes": hs6_codes,
            "trade_volume_usd": 0.0,
            "source": "anchor",
            "bom_score": 1.0,
            "bom_confidence": "high",
            "year": 2023,
            "graph_slug": slug,
        }
        all_nodes[anchor["id"]] = anchor
        totals["nodes"] += 1
        asyncio.create_task(_upsert_node(anchor))

        yield _sse("graph_update", {"new_nodes": [anchor], "new_edges": []})
        yield _sse("log", {
            "timestamp": _now_iso(), "tier": 0, "company": company_name,
            "action": "found", "hs6": hs6_codes[0] if hs6_codes else "",
            "reason": "anchor resolved", "bom_score": None,
        })

        # ---- Pre-warm chapter partner cache (avoids per-HS6 cold fetches) ----
        unique_chapters = list(dict.fromkeys(c[:2] for c in hs6_codes if c))
        yield _sse("log", {
            "timestamp": _now_iso(), "tier": 0, "company": company_name,
            "action": "normalizing",
            "hs6": ",".join(unique_chapters[:5]),
            "reason": f"pre-loading trade data for {len(unique_chapters)} HS chapter(s)",
            "bom_score": None,
        })
        yield _ping()
        await asyncio.sleep(0.01)
        await trade_data.prewarm_chapter_partners(anchor_iso2, hs6_codes)
        yield _sse("log", {
            "timestamp": _now_iso(), "tier": 0, "company": company_name,
            "action": "found",
            "hs6": ",".join(unique_chapters[:5]),
            "reason": f"trade data ready for {len(unique_chapters)} chapter(s)",
            "bom_score": None,
        })

        # ---- mutable shared state for the recursion ----
        state = {
            "all_nodes": all_nodes,
            "all_edges": all_edges,
            "totals": totals,
            "slug": slug,
            "max_depth": max_depth,
            "events": [],  # each recursive call drains this via yield
        }

        # Seed visited_hs with all user-selected HS6s so none reappears.
        root_visited: set[str] = set(hs6_codes)

        # Run tier 1 for each selected HS6 under the anchor country.
        for root_hs6 in hs6_codes:
            async for evt in _traverse_tier(
                company=anchor["normalized_name"],
                country=anchor_iso2,
                hs6=root_hs6,
                depth=1,
                visited_hs=root_visited | {root_hs6},
                parent_node_id=anchor["id"],
                state=state,
            ):
                yield evt

        # ---- snapshot + complete ----
        snapshot = {
            "nodes": list(state["all_nodes"].values()),
            "edges": state["all_edges"],
            "anchor_slug": slug,
            "last_updated": _now_iso(),
        }
        await redis_client.cache_set(f"graph:{slug}", snapshot, ttl=86400)

        yield _sse("complete", {
            "message": "ok",
            "total_nodes": state["totals"]["nodes"],
            "total_edges": state["totals"]["edges"],
            "pruned_count": state["totals"]["pruned"],
        })

    except Exception as exc:
        logger.exception("Traversal failed: %s", exc)
        yield _sse("error", {"message": str(exc)})


# ---------------------------------------------------------------------------
# Recursive tier expansion
# ---------------------------------------------------------------------------


async def _traverse_tier(
    company: str,
    country: str,
    hs6: str,
    depth: int,
    visited_hs: set[str],
    parent_node_id: str,
    state: dict[str, Any],
) -> AsyncGenerator[str, None]:
    """Recursively expand one tier of the supply chain.

    At each tier we:
      1. Ask Comtrade for the top partner *countries* exporting ``hs6``
         to ``country``. Each partner becomes a country-level node.
      2. For every new country node, recurse into its upstream candidate
         HS6 codes — filtered through
         :func:`bom_filter.filter_upstream_candidates` with cycle
         detection via ``visited_hs``.

    Events are emitted as SSE strings.
    """
    slug = state["slug"]
    max_depth = state["max_depth"]

    yield _sse("log", {
        "timestamp": _now_iso(),
        "tier": depth,
        "company": company,
        "action": "resolving_tier",
        "hs6": hs6,
        "reason": f"querying trade partners of {country} for {hs6}",
        "bom_score": None,
    })
    yield _ping()  # keep-alive before slow network call
    await asyncio.sleep(0.02)

    partners = await trade_data.get_top_partners(country, hs6, year=2022)
    if not partners:
        yield _sse("log", {
            "timestamp": _now_iso(), "tier": depth, "company": company,
            "action": "pruned", "hs6": hs6,
            "reason": "no_partners_returned", "bom_score": None,
        })

    new_country_nodes: list[dict[str, Any]] = []

    for partner in partners:
        partner_iso2 = partner["country_code"]
        partner_name = partner["country_name"]
        partner_id = _country_node_id(partner_iso2)
        volume = float(partner.get("volume_usd", 0) or 0)

        edge_meta = build_edge_metadata(
            raw_code=partner.get("hs6_supplies", hs6),
            source_country_iso2=partner_iso2,
            data_source="comtrade_2023",
        )
        edge = {
            "id": _edge_id(partner_id, parent_node_id, edge_meta["hs6"]),
            "source_id": partner_id,
            "target_id": parent_node_id,
            "hs6": edge_meta["hs6"],
            "hs_description": bom_filter._DESCRIPTIONS.get(edge_meta["hs6"], {}).get(
                "description", f"HS{edge_meta['hs6']}",
            ),
            "volume_usd": volume,
            "year": partner.get("year", 2023),
            "bom_score": 1.0,
            "bom_confidence": "high",
            "is_pruned": False,
            "raw_code": edge_meta["raw_code"],
            "hs_revision": edge_meta["hs_revision"],
            "source_country": edge_meta["source_country"],
            "revision_mismatch": edge_meta["revision_mismatch"],
            "data_source": "comtrade",
        }

        if partner_id not in state["all_nodes"]:
            node = {
                "id": partner_id,
                "raw_name": partner_name,
                "normalized_name": partner_name,
                "country_code": partner_iso2,
                "country_name": partner_name,
                "lat": partner.get("lat", 0.0),
                "lng": partner.get("lng", 0.0),
                "tier": depth,
                "hs_codes": [edge_meta["hs6"]],
                "trade_volume_usd": volume,
                "source": "comtrade",
                "bom_score": 1.0,
                "bom_confidence": "high",
                "year": partner.get("year", 2023),
                "graph_slug": slug,
            }
            state["all_nodes"][partner_id] = node
            state["totals"]["nodes"] += 1
            asyncio.create_task(_upsert_node(node))
            new_country_nodes.append((node, edge_meta["hs6"]))
            yield _sse("graph_update", {"new_nodes": [node], "new_edges": [edge]})
            yield _sse("log", {
                "timestamp": _now_iso(), "tier": depth,
                "company": partner_name, "action": "found",
                "hs6": edge_meta["hs6"], "reason": "comtrade_partner",
                "bom_score": 1.0,
            })
        else:
            yield _sse("graph_update", {"new_nodes": [], "new_edges": [edge]})

        state["all_edges"].append(edge)
        state["totals"]["edges"] += 1
        asyncio.create_task(_upsert_edge(edge, slug))
        await asyncio.sleep(0)

    # ---- recurse to next tier ----
    if depth >= max_depth:
        return

    candidate_pool = _upstream_candidate_hs_list(hs6)
    filter_result = bom_filter.filter_upstream_candidates(
        product_hs6=hs6,
        candidate_hs6_list=candidate_pool,
        visited_hs=visited_hs,
    )

    # Emit every pruned reason so the UI can show them in the log stream.
    for pruned in filter_result["pruned"]:
        state["totals"]["pruned"] += 1
        yield _sse("log", {
            "timestamp": _now_iso(), "tier": depth + 1,
            "company": company, "action": "pruned",
            "hs6": pruned["hs6"], "reason": pruned["reason"],
            "bom_score": pruned.get("score", 0.0),
        })

    # Pick the top-K accepted candidates by score to keep the fan-out
    # bounded. This is what actually drives the recursion depth.
    accepted = sorted(
        filter_result["accepted"],
        key=lambda r: r.get("score", 0),
        reverse=True,
    )[:_MAX_UPSTREAM_HS_PER_TIER]

    for country_node, _ in new_country_nodes:
        for acc in accepted:
            next_hs = acc["hs6"]
            # CRITICAL: use `|` to produce a NEW set so sibling branches
            # are not mutated by each other's additions.
            async for evt in _traverse_tier(
                company=country_node["normalized_name"],
                country=country_node["country_code"],
                hs6=next_hs,
                depth=depth + 1,
                visited_hs=visited_hs | {next_hs},
                parent_node_id=country_node["id"],
                state=state,
            ):
                yield evt
