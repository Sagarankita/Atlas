import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { getHistory } from '../api/endpoints';
import { formatNumber, timeAgo } from '../utils/format';
import { useStore } from '../store/useStore';

export default function SearchHistory() {
  const navigate = useNavigate();
  const setCurrentCompany = useStore((s) => s.setCurrentCompany);

  const { data, isLoading, error } = useQuery({
    queryKey: ['history'],
    queryFn: getHistory,
  });

  if (isLoading) {
    return (
      <section className="search-history">
        <h3 className="section-title">Recent Searches</h3>
        <p className="muted">Loading…</p>
      </section>
    );
  }

  if (error || !data?.history?.length) return null;

  const loadCached = (item) => {
    setCurrentCompany({ name: item.company_name, slug: item.company_slug });
    navigate(`/graph/${item.company_slug}?cached=1`);
  };

  return (
    <section className="search-history">
      <h3 className="section-title">Recent Searches</h3>
      <ul className="history-list">
        {data.history.map((item) => (
          <li key={item.company_slug} className="history-item">
            <div className="history-info">
              <div className="history-name">{item.company_name}</div>
              <div className="history-meta">
                <span>{formatNumber(item.node_count)} nodes</span>
                <span>·</span>
                <span>{formatNumber(item.edge_count)} edges</span>
                <span>·</span>
                <span>{formatNumber(item.countries_count)} countries</span>
                <span>·</span>
                <span>{timeAgo(item.searched_at)}</span>
              </div>
            </div>
            <button
              className="history-cta"
              type="button"
              onClick={() => loadCached(item)}
            >
              View Cached Graph
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
