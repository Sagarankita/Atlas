"""GET /api/hs/:hs6 — HS metadata with live Comtrade top-exporters."""
from __future__ import annotations

import logging

from fastapi import APIRouter

from ..models.schemas import HsDetailResponse
from ..services import bom_filter, trade_data

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/hs/{hs6}", response_model=HsDetailResponse)
async def get_hs(hs6: str) -> HsDetailResponse:
    desc = bom_filter._DESCRIPTIONS.get(hs6) or {}
    rules = bom_filter._BOM_RULES.get(hs6[:2], [])
    valid_inputs = [
        code for code, row in bom_filter._DESCRIPTIONS.items()
        if row.get("chapter") in rules and code != hs6
    ][:8]

    # Live top-trading countries via Comtrade (cached).
    logger.info("[/api/hs] fetching live partners for hs6=%s", hs6)
    partners = await trade_data.get_top_partners("US", hs6, year=2023)
    top_countries = [
        {
            "country_code": p["country_code"],
            "country_name": p["country_name"],
            "volume_usd": p["volume_usd"],
            "year": p["year"],
        }
        for p in partners[:5]
    ]

    return HsDetailResponse(
        hs6=hs6,
        description=desc.get("description", f"HS{hs6}"),
        chapter=desc.get("chapter", hs6[:2]),
        chapter_description=desc.get("chapter_desc", ""),
        bec_code="22",
        bec_category="Intermediate goods",
        bec_is_intermediate=True,
        valid_input_hs6s=valid_inputs,
        top_trading_countries=top_countries,
    )
