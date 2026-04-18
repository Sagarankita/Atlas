"""POST /api/traverse — SSE streaming graph builder."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from ..models.schemas import TraverseRequest
from ..services.traversal_engine import traverse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/traverse")
async def traverse_route(
    payload: TraverseRequest,
    request: Request,
) -> StreamingResponse:
    company_name = (payload.company_name or payload.company_slug or "").strip()
    hs6_codes = payload.hs6_codes or []
    max_depth = payload.max_depth or 2

    logger.info(
        "Traversal request: company=%r hs6_count=%d depth=%d",
        company_name, len(hs6_codes), max_depth,
    )

    # NOTE: We do NOT call `await request.is_disconnected()` inside the
    # generator — that blocks the ASGI receive channel and freezes SSE delivery.
    # Instead we just stream the generator directly; uvicorn closes the
    # connection cleanly when the client disconnects.
    headers = {
        "Cache-Control": "no-cache, no-transform",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
        "Content-Type": "text/event-stream; charset=utf-8",
    }
    return StreamingResponse(
        traverse(company_name, hs6_codes, max_depth),
        media_type="text/event-stream",
        headers=headers,
    )
