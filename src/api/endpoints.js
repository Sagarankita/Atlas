import { client } from './client';
import {
  USE_MOCK,
  mockSearch,
  mockCachedGraph,
  mockNodeDetail,
  mockHsDetail,
  mockHistory,
} from './mock';

export async function searchCompany(company_name) {
  if (USE_MOCK) return mockSearch(company_name);
  const { data } = await client.post('/api/search', { company_name });
  return data;
}

export async function getCachedGraph(companySlug) {
  if (USE_MOCK) return mockCachedGraph(companySlug);
  const { data } = await client.get(
    `/api/graph/${encodeURIComponent(companySlug)}`,
  );
  return data;
}

export async function getNodeDetail(nodeId) {
  if (USE_MOCK) return mockNodeDetail(nodeId);
  const { data } = await client.get(`/api/node/${encodeURIComponent(nodeId)}`);
  return data;
}

export async function getHsDetail(hs6) {
  if (USE_MOCK) return mockHsDetail(hs6);
  const { data } = await client.get(`/api/hs/${encodeURIComponent(hs6)}`);
  return data;
}

export async function getHistory() {
  if (USE_MOCK) return mockHistory();
  const { data } = await client.get('/api/history');
  return data;
}
