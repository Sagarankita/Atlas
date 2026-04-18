import { client } from './client';

// Real-data only. Every call hits the FastAPI backend at API_BASE.
// All calls log request start + response summary for dev observability.

function log(label, payload) {
  // eslint-disable-next-line no-console
  console.log(`[api] ${label}`, payload ?? '');
}

export async function searchCompany(company_name) {
  log('POST /api/search', { company_name });
  const { data } = await client.post('/api/search', { company_name });
  log('<- /api/search', { hsn: data?.hsn_codes?.length ?? 0, slug: data?.slug });
  return data;
}

export async function getCachedGraph(companySlug) {
  log('GET /api/graph/:slug', { companySlug });
  const { data } = await client.get(
    `/api/graph/${encodeURIComponent(companySlug)}`,
  );
  log('<- /api/graph/:slug', {
    exists: data?.exists,
    nodes: data?.graph?.nodes?.length,
    edges: data?.graph?.edges?.length,
  });
  return data;
}

export async function getNodeDetail(nodeId) {
  log('GET /api/node/:id', { nodeId });
  const { data } = await client.get(`/api/node/${encodeURIComponent(nodeId)}`);
  log('<- /api/node/:id', { id: data?.id, tier: data?.tier });
  return data;
}

export async function getHsDetail(hs6) {
  log('GET /api/hs/:hs6', { hs6 });
  const { data } = await client.get(`/api/hs/${encodeURIComponent(hs6)}`);
  log('<- /api/hs/:hs6', {
    hs6: data?.hs6,
    partners: data?.top_trading_countries?.length,
  });
  return data;
}

export async function getHistory() {
  log('GET /api/history');
  const { data } = await client.get('/api/history');
  log('<- /api/history', { count: data?.history?.length ?? 0 });
  return data;
}
