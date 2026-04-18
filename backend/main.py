"""atlas backend — FastAPI entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import neo4j_client, redis_client
from .routers import graph as graph_router
from .routers import history as history_router
from .routers import hsn as hsn_router
from .routers import search as search_router
from .routers import traverse as traverse_router
from .services import bom_filter

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("atlas")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Starting atlas backend (real-data mode, comtrade_key=%s)",
        "set" if settings.COMTRADE_API_KEY else "MISSING",
    )
    # 1. Redis + Neo4j — both optional.
    await redis_client.connect()
    await neo4j_client.connect()
    # 2. Heavy: sentence-transformer + embeddings.
    bom_filter.load_model_and_embeddings()
    logger.info("Startup complete.")
    yield
    logger.info("Shutting down atlas backend…")
    await redis_client.close()
    await neo4j_client.close()


app = FastAPI(
    title="atlas — Supply Chain Intelligence API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers — all under /api
for r in (
    search_router.router,
    traverse_router.router,
    graph_router.router,
    hsn_router.router,
    history_router.router,
):
    app.include_router(r, prefix="/api")


@app.get("/")
async def root() -> dict:
    return {
        "service": "atlas — Supply Chain Intelligence API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/health",
        "endpoints": {
            "search":    "POST /api/search",
            "traverse":  "POST /api/traverse   (SSE stream)",
            "graph":     "GET  /api/graph/{slug}",
            "node":      "GET  /api/node/{id}",
            "hs":        "GET  /api/hs/{hs6}",
            "history":   "GET  /api/history",
            "health":    "GET  /api/health",
        },
        "comtrade_key_set": bool(settings.COMTRADE_API_KEY),
    }


@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok",
        "neo4j": neo4j_client.is_available(),
        "redis": redis_client.is_available(),
        "bom_model": bom_filter._MODEL is not None,
        "comtrade_key_set": bool(settings.COMTRADE_API_KEY),
    }
