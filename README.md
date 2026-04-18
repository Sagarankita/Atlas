# ATLAS — Supply Chain Intelligence (Frontend)

React + Vite frontend for the SupplyTrace graph visualization system.

## Stack

- React 18 + Vite
- Cytoscape.js for graph visualization
- Leaflet.js (react-leaflet) for geo map
- TanStack Query for data fetching
- Zustand for global state
- Native `fetch` + `ReadableStream` for POST SSE (`/api/traverse`)
- React Router v6

Backend expected at `http://localhost:8000`.

## Setup

```bash
npm install
npm run dev
```

Open http://localhost:5173

## Mock mode

The frontend ships with a complete in-browser mock backend so you can
run the UI with **zero backend dependencies**. Mock mode is **on by
default**; you'll see a small "Mock Data" badge on the home screen.

To hit the real backend at `http://localhost:8000`, create `.env`:

```
VITE_USE_MOCK=false
```

Mocks cover every endpoint:

- `POST /api/search` — returns a realistic HSN list
- `GET  /api/history` — returns 3 recent companies
- `POST /api/traverse` — simulates an SSE stream with staged
  log + graph_update + complete events across tiers
- `GET  /api/graph/:slug` — returns a cached graph
- `GET  /api/node/:id` — returns a node with upstream/downstream
- `GET  /api/hs/:hs6` — returns HS metadata

## Routes

- `/` — Search + HSN Selection (Stages 1 & 2)
- `/graph/:companySlug` — Traversal + Exploration (Stages 3 & 4)
- `/graph/:companySlug?cached=1` — Load cached graph directly

## Structure

```
src/
  api/          # axios client, endpoints, SSE stream
  components/   # all React components
  hooks/        # useTraversal, useGraphSync, useNodeDetail
  pages/        # HomePage
  store/        # Zustand store
  styles/       # placeholder CSS (theme TBD)
  utils/        # formatters, flag emoji, slugify
```

## Notes

- Styling is intentionally minimal — the SwissMinimal theme CSS will be
  added later. Components use semantic class names only.
- POST SSE is parsed manually via `fetch()` + `ReadableStream` (see
  `src/api/traverseStream.js`).
- Cytoscape and Leaflet instances are kept mounted; toggling between Graph
  and Map uses CSS `display` only.

python3.11 -m venv /Users/anushreeupasham/AgentSofia_Syn3rgy_SofiaAbidi/backend/.venv
source /Users/anushreeupasham/AgentSofia_Syn3rgy_SofiaAbidi/backend/.venv/bin/activate
pip install -r /Users/anushreeupasham/AgentSofia_Syn3rgy_SofiaAbidi/backend/requirements.txt
cp /Users/anushreeupasham/AgentSofia_Syn3rgy_SofiaAbidi/backend/.env.example /Users/anushreeupasham/AgentSofia_Syn3rgy_SofiaAbidi/backend/.env
uvicorn backend.main:app --reload --port 8000 --app-dir /Users/anushreeupasham/AgentSofia_Syn3rgy_SofiaAbidi

npm install --prefix /Users/anushreeupasham/AgentSofia_Syn3rgy_SofiaAbidi
npm run dev --prefix /Users/anushreeupasham/AgentSofia_Syn3rgy_SofiaAbidi