"""POST /api/traverse — SSE streaming graph builder."""
from __future__ import annotations

import logging

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from ..models.schemas import TraverseRequest
from ..services.traversal_engine import traverse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/traverse")
async def traverse_route(payload: TraverseRequest) -> StreamingResponse:
    company_name = (payload.company_name or payload.company_slug or "").strip()
    hs6_codes = payload.hs6_codes or []
    max_depth = payload.max_depth or 2

    logger.info(
        "Traversal request: company=%s hs6=%s depth=%s",
        company_name, hs6_codes, max_depth,
    )

    gen = traverse(company_name, hs6_codes, max_depth)

    headers = {
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    }
    return StreamingResponse(
        gen,
        media_type="text/event-stream",
        headers=headers,
    )
