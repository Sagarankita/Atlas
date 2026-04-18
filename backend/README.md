# atlas backend — Phase 1

FastAPI + Neo4j + Redis + sentence-transformers.

## Quick start

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # defaults are fine; USE_MOCK_DATA=true
uvicorn backend.main:app --reload --port 8000
```

Hit `http://localhost:8000/api/health` to verify:

```json
{"status": "ok", "neo4j": false, "redis": false, "bom_model": true, "mock_mode": true}
```

Neo4j/Redis being `false` is fine — the backend degrades gracefully.
When `USE_MOCK_DATA=true` the entire system runs with zero external
dependencies.

## Endpoints

| Method | Path                  | Purpose                                  |
| ------ | --------------------- | ---------------------------------------- |
| POST   | `/api/search`         | Resolve company → HSN profile            |
| POST   | `/api/traverse`       | SSE stream of a BFS traversal run        |
| GET    | `/api/graph/{slug}`   | Return a cached full graph               |
| GET    | `/api/node/{id}`      | Return a node with up/downstream         |
| GET    | `/api/hs/{hs6}`       | HS6 metadata + valid upstream chapters   |
| GET    | `/api/history`        | Recently-built graphs                    |
| GET    | `/api/health`         | Liveness + component status              |

## Architecture

- `main.py` — FastAPI app, lifespan initialises Neo4j, Redis, and the
  sentence-transformer model + HS6 embeddings once.
- `services/trade_data.py` — switch between hand-curated mock catalog
  (15 companies × 3-tier real-world supply chains) and
  ImportYeti / UN Comtrade fetchers. Every external call is wrapped
  in try/except with silent fallback to mock data.
- `services/bom_filter.py` — three-gate BOM scorer: chapter rule →
  HS6 embedding cosine → context similarity to chapter centroids.
  Combined score = 0.4 · base + 0.6 · context. Threshold from
  `BOM_THRESHOLD` env (default 0.35).
- `services/traversal_engine.py` — BFS generator yielding SSE events.
  Neo4j writes are fire-and-forget via `asyncio.create_task`. Full
  graph snapshot is cached in Redis at `graph:{slug}` TTL=86400.
- `db/neo4j_client.py` + `db/redis_client.py` — singletons, both
  gracefully degrade when the service is unavailable.

## Mock data

Accurate to real public-domain sourcing relationships:
Apple → TSMC · Samsung Electronics · Foxconn · Pegatron · Luxshare ·
Samsung SDI · Murata · BOE · Largan. TSMC → ASML · Applied Materials ·
Tokyo Electron · Lam Research · KLA · Shin-Etsu · SUMCO.
Tesla → Panasonic · CATL · LGES · Bosch · Denso · ZF · Magna.
Boeing → Spirit AeroSystems · GE Aviation · Rolls-Royce · Safran ·
Honeywell · Raytheon.
See `services/trade_data.py` for all 15 companies.

## Contract with the frontend

SSE events stream in the shape the atlas frontend expects:

```
data: {"event_type": "log", "data": {...}}\n\n
data: {"event_type": "graph_update", "data": {"new_nodes":[...], "new_edges":[...]}}\n\n
data: {"event_type": "complete", "data": {"total_nodes":N,"total_edges":E,"pruned_count":P}}\n\n
```

Pydantic models include field aliases so the JSON shape matches both
the Phase 1 spec field names AND the frontend's camel/snake preferences.
