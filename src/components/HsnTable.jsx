import { useMemo, useState } from 'react';
import { useStore } from '../store/useStore';
import { formatNumber } from '../utils/format';

const COLUMNS = [
  { key: 'hs6', label: 'HS6' },
  { key: 'description', label: 'Description' },
  { key: 'chapter', label: 'Chapter' },
  { key: 'bec_category', label: 'BEC Category' },
  { key: 'volume_usd', label: 'Import Volume' },
  { key: 'top_exporters', label: 'Top Exporters' },
];

function formatVolume(v) {
  if (!v || v === 0) return '—';
  if (v >= 1e9) return `$${(v / 1e9).toFixed(1)}B`;
  if (v >= 1e6) return `$${(v / 1e6).toFixed(1)}M`;
  if (v >= 1e3) return `$${(v / 1e3).toFixed(0)}K`;
  return `$${v.toFixed(0)}`;
}

export default function HsnTable() {
  const searchResult = useStore((s) => s.searchResult);
  const selectedHsn = useStore((s) => s.selectedHsn);
  const toggleHsnSelection = useStore((s) => s.toggleHsnSelection);
  const selectAllHsn = useStore((s) => s.selectAllHsn);
  const clearHsnSelection = useStore((s) => s.clearHsnSelection);

  // Default sort: by real import volume descending
  const [sortKey, setSortKey] = useState('volume_usd');
  const [sortDir, setSortDir] = useState('desc');
  const [filter, setFilter] = useState('');
  const [showLiveOnly, setShowLiveOnly] = useState(false);

  const rows = useMemo(() => {
    if (!searchResult?.hsn_codes) return [];
    const f = filter.trim().toLowerCase();
    let data = searchResult.hsn_codes.filter((r) => {
      if (showLiveOnly && !(r.volume_usd > 0)) return false;
      if (!f) return true;
      return (
        r.description?.toLowerCase().includes(f) ||
        r.hs6?.toLowerCase().includes(f)
      );
    });
    data = [...data].sort((a, b) => {
      let av = a[sortKey];
      let bv = b[sortKey];
      if (sortKey === 'top_exporters') {
        av = (av || []).join(',');
        bv = (bv || []).join(',');
      }
      if (typeof av === 'number' && typeof bv === 'number') {
        return sortDir === 'asc' ? av - bv : bv - av;
      }
      av = String(av ?? '');
      bv = String(bv ?? '');
      return sortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
    });
    return data;
  }, [searchResult, sortKey, sortDir, filter, showLiveOnly]);

  const liveCount = useMemo(
    () => (searchResult?.hsn_codes || []).filter((r) => r.volume_usd > 0).length,
    [searchResult],
  );

  const onSort = (key) => {
    if (sortKey === key) {
      setSortDir(sortDir === 'asc' ? 'desc' : 'asc');
    } else {
      setSortKey(key);
      setSortDir(key === 'volume_usd' ? 'desc' : 'asc');
    }
  };

  const allSelected =
    searchResult?.hsn_codes &&
    searchResult.hsn_codes.length > 0 &&
    selectedHsn.length === searchResult.hsn_codes.length;

  return (
    <div className="hsn-table-wrap">
      <div className="hsn-table-toolbar">
        <input
          className="hsn-filter-input"
          placeholder="Filter by description or HS6…"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        />
        {liveCount > 0 && (
          <label className="hsn-live-toggle" title="Show only codes with real import volume data">
            <input
              type="checkbox"
              checked={showLiveOnly}
              onChange={(e) => setShowLiveOnly(e.target.checked)}
            />
            <span>Live data only ({liveCount})</span>
          </label>
        )}
        <button
          type="button"
          className="hsn-select-toggle"
          onClick={() => (allSelected ? clearHsnSelection() : selectAllHsn())}
        >
          {allSelected ? 'Deselect All' : 'Select All'}
        </button>
      </div>

      {liveCount > 0 && (
        <div className="hsn-live-banner">
          <span className="live-dot" /> {liveCount} codes enriched with real import data
          {searchResult?.anchor_country && (
            <span className="anchor-badge">{searchResult.anchor_country}</span>
          )}
        </div>
      )}

      <div className="hsn-table-scroll">
        <table className="hsn-table">
          <thead>
            <tr>
              <th className="col-check"></th>
              {COLUMNS.map((c) => (
                <th
                  key={c.key}
                  className={`col-${c.key} sortable${
                    sortKey === c.key ? ` sorted-${sortDir}` : ''
                  }`}
                  onClick={() => onSort(c.key)}
                >
                  {c.label}
                  {sortKey === c.key ? (sortDir === 'asc' ? ' ▲' : ' ▼') : ''}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const selected = selectedHsn.includes(row.hs6);
              const isNonIntermediate = row.bec_is_intermediate === false;
              const hasLiveData = row.volume_usd > 0;
              return (
                <tr
                  key={row.hs6}
                  className={[
                    selected ? 'row-selected' : '',
                    isNonIntermediate ? 'row-non-intermediate' : '',
                    hasLiveData ? 'row-live' : '',
                  ]
                    .filter(Boolean)
                    .join(' ')}
                  onClick={() => toggleHsnSelection(row.hs6)}
                  title={
                    isNonIntermediate
                      ? `This code is classified as a ${
                          /consumer/i.test(row.bec_category)
                            ? 'consumer'
                            : 'capital'
                        } good. Including it may reduce BOM filter precision.`
                      : undefined
                  }
                >
                  <td className="col-check" onClick={(e) => e.stopPropagation()}>
                    <input
                      type="checkbox"
                      checked={selected}
                      onChange={() => toggleHsnSelection(row.hs6)}
                    />
                  </td>
                  <td className="col-hs6 mono">
                    {row.hs6}
                    {hasLiveData && (
                      <span className="live-chip" title={`Source: ${row.data_source || 'live'}`}>●</span>
                    )}
                  </td>
                  <td className="col-description">
                    {row.description}
                    {isNonIntermediate && (
                      <span className="warn-indicator" aria-label="non-intermediate">
                        ⚠
                      </span>
                    )}
                  </td>
                  <td className="col-chapter">
                    <span className="chapter-code">{row.chapter}</span>
                    <span className="chapter-desc">{row.chapter_description}</span>
                  </td>
                  <td className="col-bec">
                    <span className="bec-chip">{row.bec_category}</span>
                  </td>
                  <td className="col-volume">
                    {hasLiveData ? (
                      <span className="volume-badge">{formatVolume(row.volume_usd)}</span>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                  <td className="col-exporters">
                    {(row.top_exporters || []).slice(0, 3).map((c) => (
                      <span key={c} className="country-pill">
                        {c}
                      </span>
                    ))}
                  </td>
                </tr>
              );
            })}
            {rows.length === 0 && (
              <tr>
                <td colSpan={COLUMNS.length + 1} className="empty-row">
                  No codes match your filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
