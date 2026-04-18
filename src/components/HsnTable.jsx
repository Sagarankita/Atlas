import { useMemo, useState } from 'react';
import { useStore } from '../store/useStore';
import { formatNumber } from '../utils/format';

const COLUMNS = [
  { key: 'hs6', label: 'HS6' },
  { key: 'description', label: 'Description' },
  { key: 'chapter', label: 'Chapter' },
  { key: 'bec_category', label: 'BEC Category' },
  { key: 'shipment_count', label: 'Shipments' },
  { key: 'top_exporters', label: 'Top Exporters' },
];

export default function HsnTable() {
  const searchResult = useStore((s) => s.searchResult);
  const selectedHsn = useStore((s) => s.selectedHsn);
  const toggleHsnSelection = useStore((s) => s.toggleHsnSelection);
  const selectAllHsn = useStore((s) => s.selectAllHsn);
  const clearHsnSelection = useStore((s) => s.clearHsnSelection);

  const [sortKey, setSortKey] = useState('shipment_count');
  const [sortDir, setSortDir] = useState('desc');
  const [filter, setFilter] = useState('');

  const rows = useMemo(() => {
    if (!searchResult?.hsn_codes) return [];
    const f = filter.trim().toLowerCase();
    let data = searchResult.hsn_codes.filter((r) => {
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
  }, [searchResult, sortKey, sortDir, filter]);

  const onSort = (key) => {
    if (sortKey === key) {
      setSortDir(sortDir === 'asc' ? 'desc' : 'asc');
    } else {
      setSortKey(key);
      setSortDir(key === 'shipment_count' ? 'desc' : 'asc');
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
        <button
          type="button"
          className="hsn-select-toggle"
          onClick={() => (allSelected ? clearHsnSelection() : selectAllHsn())}
        >
          {allSelected ? 'Deselect All' : 'Select All'}
        </button>
      </div>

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
              return (
                <tr
                  key={row.hs6}
                  className={[
                    selected ? 'row-selected' : '',
                    isNonIntermediate ? 'row-non-intermediate' : '',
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
                  <td className="col-hs6 mono">{row.hs6}</td>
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
                  <td className="col-shipments">
                    {formatNumber(row.shipment_count)}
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
