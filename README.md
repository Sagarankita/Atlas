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
