"""GET /api/graph/:slug and GET /api/node/:id."""
from __future__ import annotations

import logging
from datetime import datetime

from fastapi import APIRouter

from ..db import neo4j_client, redis_client
from ..models.schemas import GraphResponse, NodeDetailResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/graph/{slug}", response_model=GraphResponse)
async def get_graph(slug: str) -> GraphResponse:
    cache_key = f"graph:{slug}"
    cached = await redis_client.cache_get(cache_key)
    if cached:
        last_updated = cached.get("last_updated")
        try:
            last_updated_dt = (
                datetime.fromisoformat(last_updated) if isinstance(last_updated, str) else None
            )
        except Exception:
            last_updated_dt = None
        return GraphResponse(
            exists=True,
            last_updated=last_updated_dt,
            graph={"nodes": cached.get("nodes", []), "edges": cached.get("edges", [])},
            meta={"source": "redis_cache"},
        )

    # Fallback to Neo4j
    rows = await neo4j_client.run_query(
        """
        MATCH (a:Company)-[r:TRADES_WITH]->(b:Company)
        WHERE a.graph_slug = $slug OR b.graph_slug = $slug OR r.graph_slug = $slug
        RETURN a, r, b
        LIMIT 2000
        """,
        {"slug": slug},
    )
    if not rows:
        return GraphResponse(exists=False, graph={"nodes": [], "edges": []}, meta={"source": "empty"})

    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    for row in rows:
        a = dict(row.get("a") or {})
        b = dict(row.get("b") or {})
        r = dict(row.get("r") or {})
        if a.get("id"):
            nodes[a["id"]] = a
        if b.get("id"):
            nodes[b["id"]] = b
        if r.get("id"):
            edges.append(r)

    return GraphResponse(
        exists=True,
        graph={"nodes": list(nodes.values()), "edges": edges},
        meta={"source": "neo4j"},
    )


@router.get("/node/{node_id}", response_model=NodeDetailResponse)
async def get_node(node_id: str) -> NodeDetailResponse:
    # Try Neo4j first
    rows = await neo4j_client.run_query(
        """
        MATCH (c:Company {id: $id})
        OPTIONAL MATCH (up:Company)-[e_up:TRADES_WITH]->(c)
        OPTIONAL MATCH (c)-[e_dn:TRADES_WITH]->(dn:Company)
        RETURN c, collect(DISTINCT up) AS ups, collect(DISTINCT e_up) AS ups_e,
                   collect(DISTINCT dn) AS dns, collect(DISTINCT e_dn) AS dns_e
        """,
        {"id": node_id},
    )

    if rows:
        r = rows[0]
        c = dict(r.get("c") or {})
        if c:
            ups = [dict(n) for n in (r.get("ups") or []) if n]
            dns = [dict(n) for n in (r.get("dns") or []) if n]
            ups_e = [dict(e) for e in (r.get("ups_e") or []) if e]
            dns_e = [dict(e) for e in (r.get("dns_e") or []) if e]
            return NodeDetailResponse(
                **c,
                upstream_nodes=ups,
                downstream_nodes=dns,
                upstream_edges=ups_e,
                downstream_edges=dns_e,
            )

    # Fallback: search every cached graph
    return await _lookup_node_from_cache(node_id)


async def _lookup_node_from_cache(node_id: str) -> NodeDetailResponse:
    # Scan cached graphs for the node. This is a best-effort fallback used
    # when Neo4j is unavailable (e.g. in mock-only dev mode).
    for key in ("graph:apple-inc", "graph:tesla", "graph:samsung-electronics"):
        cached = await redis_client.cache_get(key)
        if not cached:
            continue
        nodes = cached.get("nodes", [])
        edges = cached.get("edges", [])
        node = next((n for n in nodes if n.get("id") == node_id), None)
        if not node:
            continue
        ups_e = [e for e in edges if e.get("target_id") == node_id]
        dns_e = [e for e in edges if e.get("source_id") == node_id]
        ups_ids = {e["source_id"] for e in ups_e}
        dns_ids = {e["target_id"] for e in dns_e}
        ups = [n for n in nodes if n.get("id") in ups_ids]
        dns = [n for n in nodes if n.get("id") in dns_ids]
        return NodeDetailResponse(
            **node,
            upstream_nodes=ups,
            downstream_nodes=dns,
            upstream_edges=ups_e,
            downstream_edges=dns_e,
        )

    # Nothing found — return a stub so the frontend doesn't error.
    return NodeDetailResponse(
        id=node_id,
        normalized_name=node_id,
        country_code="UN",
        country_name="Unknown",
        lat=0.0,
        lng=0.0,
        tier=0,
        hs_codes=[],
    )
