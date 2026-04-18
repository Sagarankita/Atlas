import { client } from './client';

export async function searchCompany(company_name) {
  const { data } = await client.post('/api/search', { company_name });
  return data;
}

export async function getCachedGraph(companySlug) {
  const { data } = await client.get(`/api/graph/${encodeURIComponent(companySlug)}`);
  return data;
}

export async function getNodeDetail(nodeId) {
  const { data } = await client.get(`/api/node/${encodeURIComponent(nodeId)}`);
  return data;
}

export async function getHsDetail(hs6) {
  const { data } = await client.get(`/api/hs/${encodeURIComponent(hs6)}`);
  return data;
}

export async function getHistory() {
  const { data } = await client.get('/api/history');
  return data;
}
