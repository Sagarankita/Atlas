"""Pydantic v2 schemas — match Phase 1 spec and the atlas frontend contract.

Fields used by the frontend are included as aliases/extras where the
Phase 1 field name differs (e.g. `shipments` vs `shipment_count`).
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# ---------- Search ----------

class SearchRequest(BaseModel):
    company_name: str = Field(..., min_length=2)


class HsnRow(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    hs6: str
    description: str
    chapter: str
    chapter_description: str = ""

    shipment_count: int = 0
    top_exporters: list[str] = Field(default_factory=list)

    bec_category: str = "Intermediate goods"
    bec_code: str = "22"
    bec_is_intermediate: bool = True

    # Real import volume from Comtrade/OEC (0 for static fallback rows)
    volume_usd: float = 0.0
    data_source: str = "static"


class SearchResponse(BaseModel):
    company_name: str
    resolved_name: str
    slug: str
    hsn_codes: list[HsnRow]
    anchor_country: str = ""  # ISO2 of the resolved anchor company country


# ---------- Traverse ----------

class TraverseRequest(BaseModel):
    company_name: str | None = None
    company_slug: str | None = None
    hs6_codes: list[str] = Field(default_factory=list, alias="selected_hsn")
    max_depth: int = Field(default=2, alias="depth", ge=1, le=3)

    model_config = ConfigDict(populate_by_name=True)


# ---------- Graph primitives ----------

class GraphNode(BaseModel):
    id: str
    raw_name: str | None = None
    normalized_name: str
    country_code: str
    country_name: str
    lat: float
    lng: float
    tier: int
    hs_codes: list[str] = Field(default_factory=list)
    trade_volume_usd: float = 0.0
    source: str = "mock"
    bom_score: float = 0.0
    bom_confidence: str = "medium"
    year: int = 2023


class GraphEdge(BaseModel):
    id: str
    source_id: str = Field(alias="source")
    target_id: str = Field(alias="target")
    hs6: str
    hs_description: str = Field(alias="description")
    volume_usd: float = 0.0
    year: int = 2023
    bom_score: float = 0.0
    bom_confidence: str = "medium"
    is_pruned: bool = False

    model_config = ConfigDict(populate_by_name=True)


class GraphResponse(BaseModel):
    exists: bool = True
    last_updated: datetime | None = None
    graph: dict[str, Any]
    meta: dict[str, Any] = Field(default_factory=dict)


class NodeDetailResponse(GraphNode):
    upstream_nodes: list[GraphNode] = Field(default_factory=list)
    downstream_nodes: list[GraphNode] = Field(default_factory=list)
    upstream_edges: list[GraphEdge] = Field(default_factory=list)
    downstream_edges: list[GraphEdge] = Field(default_factory=list)


# ---------- History ----------

class HistoryItem(BaseModel):
    company_name: str
    company_slug: str
    searched_at: datetime
    node_count: int
    edge_count: int
    anchor_hs6_codes: list[str] = Field(default_factory=list)
    countries_count: int = 0


class HistoryResponse(BaseModel):
    history: list[HistoryItem]


# ---------- HS detail ----------

class HsDetailResponse(BaseModel):
    hs6: str
    description: str
    chapter: str
    chapter_description: str
    bec_code: str = "22"
    bec_category: str = "Intermediate goods"
    bec_is_intermediate: bool = True
    valid_input_hs6s: list[str] = Field(default_factory=list)
    top_trading_countries: list[dict[str, Any]] = Field(default_factory=list)


# ---------- SSE ----------

SSEEventType = Literal["log", "graph_update", "complete", "error"]


class SSEEvent(BaseModel):
    event_type: SSEEventType
    data: dict[str, Any]
