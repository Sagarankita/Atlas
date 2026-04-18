/* ============================================================
   atlas — Mock data layer
   Enabled when VITE_USE_MOCK=true (default in dev if unset).
   Provides sample data for every backend endpoint so the UI
   is fully usable without the Python backend running.
   ============================================================ */

import { slugify } from '../utils/format';

export const USE_MOCK =
  import.meta.env?.VITE_USE_MOCK !== 'false';

// ---------- Sample catalogue ----------

const SAMPLE_HSN = [
  {
    hs6: '854231',
    description: 'Processors and controllers',
    chapter: '85',
    chapter_description: 'Electrical machinery and equipment',
    shipment_count: 18234,
    top_exporters: ['Taiwan', 'South Korea', 'China'],
    bec_category: 'Parts and accessories of capital goods',
    bec_code: '42',
    bec_is_intermediate: true,
  },
  {
    hs6: '854239',
    description: 'Other electronic integrated circuits',
    chapter: '85',
    chapter_description: 'Electrical machinery and equipment',
    shipment_count: 12540,
    top_exporters: ['South Korea', 'Taiwan', 'Japan'],
    bec_category: 'Parts and accessories of capital goods',
    bec_code: '42',
    bec_is_intermediate: true,
  },
  {
    hs6: '851770',
    description: 'Parts for telephones and network apparatus',
    chapter: '85',
    chapter_description: 'Electrical machinery and equipment',
    shipment_count: 9720,
    top_exporters: ['China', 'Vietnam', 'Mexico'],
    bec_category: 'Parts and accessories of capital goods',
    bec_code: '42',
    bec_is_intermediate: true,
  },
  {
    hs6: '847330',
    description: 'Parts and accessories for computers',
    chapter: '84',
    chapter_description: 'Nuclear reactors, boilers, machinery',
    shipment_count: 7341,
    top_exporters: ['China', 'Taiwan', 'Thailand'],
    bec_category: 'Parts and accessories of capital goods',
    bec_code: '42',
    bec_is_intermediate: true,
  },
  {
    hs6: '850760',
    description: 'Lithium-ion batteries',
    chapter: '85',
    chapter_description: 'Electrical machinery and equipment',
    shipment_count: 5210,
    top_exporters: ['China', 'South Korea', 'Japan'],
    bec_category: 'Intermediate goods',
    bec_code: '22',
    bec_is_intermediate: true,
  },
  {
    hs6: '852871',
    description: 'Reception apparatus for television',
    chapter: '85',
    chapter_description: 'Electrical machinery and equipment',
    shipment_count: 430,
    top_exporters: ['China', 'Mexico', 'Vietnam'],
    bec_category: 'Consumer goods, durable',
    bec_code: '61',
    bec_is_intermediate: false,
  },
  {
    hs6: '902610',
    description: 'Instruments for measuring flow of liquids',
    chapter: '90',
    chapter_description: 'Optical and precision instruments',
    shipment_count: 980,
    top_exporters: ['Germany', 'United States', 'Japan'],
    bec_category: 'Capital goods',
    bec_code: '41',
    bec_is_intermediate: false,
  },
];

const SAMPLE_COUNTRIES = [
  { cc: 'US', name: 'United States', lat: 37.0902, lng: -95.7129 },
  { cc: 'CN', name: 'China', lat: 35.8617, lng: 104.1954 },
  { cc: 'TW', name: 'Taiwan', lat: 23.6978, lng: 120.9605 },
  { cc: 'KR', name: 'South Korea', lat: 35.9078, lng: 127.7669 },
  { cc: 'JP', name: 'Japan', lat: 36.2048, lng: 138.2529 },
  { cc: 'DE', name: 'Germany', lat: 51.1657, lng: 10.4515 },
  { cc: 'VN', name: 'Vietnam', lat: 14.0583, lng: 108.2772 },
  { cc: 'MX', name: 'Mexico', lat: 23.6345, lng: -102.5528 },
  { cc: 'TH', name: 'Thailand', lat: 15.87, lng: 100.9925 },
  { cc: 'MY', name: 'Malaysia', lat: 4.2105, lng: 101.9758 },
  { cc: 'IN', name: 'India', lat: 20.5937, lng: 78.9629 },
];

const SUPPLIER_NAMES = [
  'Hon Hai Precision', 'TSMC', 'Samsung Electronics', 'SK Hynix',
  'Murata Mfg', 'Pegatron', 'Wistron', 'Luxshare Precision',
  'Japan Display', 'AAC Technologies', 'Goertek', 'Largan Precision',
  'Catcher Technology', 'BOE Technology', 'LG Display', 'Amphenol',
  'Flex Ltd', 'Jabil', 'Compal Electronics', 'Quanta Computer',
];

let __rngState = 42;
function rand() {
  __rngState = (__rngState * 1103515245 + 12345) & 0x7fffffff;
  return __rngState / 0x7fffffff;
}
function pick(arr) { return arr[Math.floor(rand() * arr.length)]; }

// ---------- Endpoint mocks ----------

export async function mockSearch(company_name) {
  await delay(600);
  return {
    company_name,
    resolved_name: titleCase(company_name),
    hsn_codes: SAMPLE_HSN,
  };
}

export async function mockHistory() {
  await delay(200);
  return {
    history: [
      {
        company_name: 'Apple Inc',
        company_slug: 'apple-inc',
        searched_at: new Date(Date.now() - 45 * 60 * 1000).toISOString(),
        node_count: 47,
        edge_count: 86,
        anchor_hs6_codes: ['854231', '854239', '851770'],
        countries_count: 11,
      },
      {
        company_name: 'Tesla',
        company_slug: 'tesla',
        searched_at: new Date(Date.now() - 6 * 60 * 60 * 1000).toISOString(),
        node_count: 32,
        edge_count: 54,
        anchor_hs6_codes: ['850760', '854231'],
        countries_count: 8,
      },
      {
        company_name: 'Nike',
        company_slug: 'nike',
        searched_at: new Date(Date.now() - 2 * 24 * 60 * 60 * 1000).toISOString(),
        node_count: 21,
        edge_count: 34,
        anchor_hs6_codes: ['640411'],
        countries_count: 6,
      },
    ],
  };
}

export async function mockCachedGraph(slug) {
  await delay(300);
  const { nodes, edges } = buildGraph(slug || 'apple-inc', 2);
  return {
    exists: true,
    last_updated: new Date(Date.now() - 30 * 60 * 1000).toISOString(),
    graph: { nodes, edges },
  };
}

export async function mockNodeDetail(nodeId) {
  await delay(180);
  const node = sampleNodeById(nodeId);
  const upstream = Array.from({ length: 3 }, (_, i) =>
    sampleNodeById(`${nodeId}-up-${i}`, (node.tier || 0) + 1),
  );
  const downstream = (node.tier || 0) === 0
    ? []
    : [sampleNodeById(`${nodeId}-dn-0`, Math.max(0, (node.tier || 0) - 1))];
  return {
    ...node,
    upstream_nodes: upstream,
    downstream_nodes: downstream,
    upstream_edges: upstream.map((n) => makeEdge(n.id, node.id)),
    downstream_edges: downstream.map((n) => makeEdge(node.id, n.id)),
  };
}

export async function mockHsDetail(hs6) {
  await delay(120);
  const hs = SAMPLE_HSN.find((h) => h.hs6 === hs6) || SAMPLE_HSN[0];
  return {
    hs6: hs.hs6,
    description: hs.description,
    bec_code: hs.bec_code,
    bec_category: hs.bec_category,
    bec_is_intermediate: hs.bec_is_intermediate,
    valid_input_hs6s: SAMPLE_HSN.filter((h) => h.hs6 !== hs.hs6)
      .slice(0, 3)
      .map((h) => h.hs6),
    top_trading_countries: SAMPLE_COUNTRIES.slice(0, 5).map((c, i) => ({
      country: c.name,
      volume_usd: Math.round(1_500_000_000 / (i + 1)),
    })),
  };
}

// ---------- Mock SSE stream (for /api/traverse) ----------

export function mockTraverseStream(
  { company_name, hs6_codes = [], max_depth = 2 },
  handlers = {},
) {
  let cancelled = false;
  const timers = [];

  const { nodes, edges } = buildGraph(slugify(company_name), max_depth);
  // Group nodes by tier to deliver them in waves
  const tiers = new Map();
  for (const n of nodes) {
    if (!tiers.has(n.tier)) tiers.set(n.tier, []);
    tiers.get(n.tier).push(n);
  }

  let t = 0;
  let total_nodes = 0;
  let total_edges = 0;
  let pruned_count = 0;

  const schedule = (delay_ms, fn) => {
    const id = setTimeout(() => {
      if (!cancelled) fn();
    }, delay_ms);
    timers.push(id);
  };

  // Emit initial log
  schedule((t += 100), () => {
    handlers.onLog &&
      handlers.onLog({
        timestamp: new Date().toISOString(),
        tier: 0,
        company: company_name,
        action: 'normalizing',
        hs6: hs6_codes[0] || '000000',
        reason: 'resolving company identity',
        bom_score: null,
      });
  });

  // Emit root node
  const root = nodes.find((n) => n.tier === 0);
  if (root) {
    schedule((t += 300), () => {
      total_nodes += 1;
      handlers.onGraphUpdate &&
        handlers.onGraphUpdate({ new_nodes: [root], new_edges: [] });
      handlers.onLog &&
        handlers.onLog({
          timestamp: new Date().toISOString(),
          tier: 0,
          company: root.normalized_name,
          action: 'found',
          hs6: hs6_codes[0] || '000000',
          reason: 'anchor company resolved',
          bom_score: null,
        });
    });
  }

  // Emit each tier incrementally
  for (let tier = 1; tier <= max_depth; tier++) {
    const tierNodes = tiers.get(tier) || [];
    tierNodes.forEach((n, i) => {
      schedule((t += 250 + Math.floor(rand() * 180)), () => {
        const relatedEdges = edges.filter(
          (e) => e.target_id === n.id || e.source_id === n.id,
        );
        total_nodes += 1;
        total_edges += relatedEdges.length;
        handlers.onGraphUpdate &&
          handlers.onGraphUpdate({
            new_nodes: [n],
            new_edges: relatedEdges,
          });
        handlers.onLog &&
          handlers.onLog({
            timestamp: new Date().toISOString(),
            tier,
            company: n.normalized_name,
            action: 'found',
            hs6: pick(hs6_codes.length ? hs6_codes : ['854231']),
            reason: `matched BOM pattern at tier ${tier}`,
            bom_score: Number((0.55 + rand() * 0.4).toFixed(2)),
          });

        // Occasionally emit a prune log
        if (i % 3 === 1) {
          pruned_count += 1;
          handlers.onLog &&
            handlers.onLog({
              timestamp: new Date().toISOString(),
              tier,
              company: `${n.normalized_name} (variant)`,
              action: 'pruned',
              hs6: pick(hs6_codes.length ? hs6_codes : ['852871']),
              reason: 'below BOM confidence threshold',
              bom_score: Number((0.2 + rand() * 0.2).toFixed(2)),
            });
        }
      });
    });
  }

  // Complete
  schedule((t += 400), () => {
    handlers.onComplete &&
      handlers.onComplete({
        message: 'traversal complete',
        total_nodes,
        total_edges,
        pruned_count,
      });
    handlers.onDone && handlers.onDone();
  });

  return {
    cancel() {
      cancelled = true;
      timers.forEach((id) => clearTimeout(id));
    },
  };
}

// ---------- Graph builder ----------

function buildGraph(seedSlug, depth) {
  // Reset RNG from slug for stable graphs per-company
  __rngState = hashString(seedSlug) || 42;

  const nodes = [];
  const edges = [];
  const root = {
    id: `${seedSlug}-root`,
    raw_name: titleCase(seedSlug.replace(/-/g, ' ')),
    normalized_name: titleCase(seedSlug.replace(/-/g, ' ')),
    country_code: 'US',
    country_name: 'United States',
    lat: 37.33,
    lng: -122.03,
    tier: 0,
    hs_codes: SAMPLE_HSN.slice(0, 3).map((h) => h.hs6),
    trade_volume_usd: 380_000_000_000,
    source: 'importyeti',
  };
  nodes.push(root);

  const tierCounts = { 1: 6, 2: 10, 3: 12 };
  const prevByTier = { 0: [root] };

  for (let t = 1; t <= Math.min(depth, 3); t++) {
    const count = tierCounts[t] || 6;
    const prev = prevByTier[t - 1];
    const layer = [];
    for (let i = 0; i < count; i++) {
      const country = pick(SAMPLE_COUNTRIES);
      const jitterLat = (rand() - 0.5) * 8;
      const jitterLng = (rand() - 0.5) * 14;
      const name = `${pick(SUPPLIER_NAMES)}${i % 2 === 0 ? '' : ` ${romanize(i + 1)}`}`;
      const n = {
        id: `${seedSlug}-t${t}-${i}`,
        raw_name: name,
        normalized_name: name,
        country_code: country.cc,
        country_name: country.name,
        lat: country.lat + jitterLat,
        lng: country.lng + jitterLng,
        tier: t,
        hs_codes: [pick(SAMPLE_HSN).hs6, pick(SAMPLE_HSN).hs6],
        trade_volume_usd: Math.round(
          (10 ** (4 - t)) * (1 + rand() * 9) * 1_000_000,
        ),
        source: pick(['importyeti', 'comtrade', 'inferred']),
      };
      nodes.push(n);
      layer.push(n);

      // Connect to 1-2 upstream parents (buyer is parent tier)
      const parents = shuffle(prev).slice(0, 1 + (rand() < 0.3 ? 1 : 0));
      parents.forEach((p) => edges.push(makeEdge(n.id, p.id)));
    }
    prevByTier[t] = layer;
  }

  return { nodes, edges };
}

function makeEdge(source_id, target_id) {
  const score = Number((0.3 + rand() * 0.7).toFixed(2));
  const confidence = score > 0.7 ? 'high' : score > 0.45 ? 'medium' : 'low';
  const hs = pick(SAMPLE_HSN);
  return {
    id: `e-${source_id}->${target_id}`,
    source_id,
    target_id,
    hs6: hs.hs6,
    hs_description: hs.description,
    volume_usd: Math.round((0.5 + rand() * 40) * 1_000_000),
    year: 2023 + Math.floor(rand() * 2),
    bom_score: score,
    bom_confidence: confidence,
    is_pruned: false,
  };
}

function sampleNodeById(id, tier = 0) {
  const country = pick(SAMPLE_COUNTRIES);
  const name = pick(SUPPLIER_NAMES);
  return {
    id,
    raw_name: name,
    normalized_name: name,
    country_code: country.cc,
    country_name: country.name,
    lat: country.lat,
    lng: country.lng,
    tier,
    hs_codes: [pick(SAMPLE_HSN).hs6, pick(SAMPLE_HSN).hs6],
    trade_volume_usd: Math.round((10 ** (4 - tier)) * 1_000_000),
    source: pick(['importyeti', 'comtrade', 'inferred']),
  };
}

// ---------- Utilities ----------

function delay(ms) { return new Promise((r) => setTimeout(r, ms)); }
function titleCase(s) {
  return String(s || '').replace(/\w\S*/g, (w) => w[0].toUpperCase() + w.slice(1).toLowerCase());
}
function shuffle(arr) {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}
function hashString(s) {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) & 0x7fffffff;
  return h;
}
function romanize(n) {
  const m = ['', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII'];
  return m[n] || String(n);
}
