import { useState } from 'react';
import { useStore } from '../store/useStore';
import { useNodeDetail } from '../hooks/useNodeDetail';
import { useTraversal } from '../hooks/useTraversal';
import {
  countryFlag,
  formatVolume,
  sourceLabel,
} from '../utils/format';
import NodeCard from './NodeCard';

export default function NodeDetailPanel() {
  const { nodeDetail, isLoading } = useNodeDetail();
  const clearSelection = useStore((s) => s.clearSelection);
  const setSelectedNode = useStore((s) => s.setSelectedNode);
  const selectedDepth = useStore((s) => s.selectedDepth);
  const isTraversing = useStore((s) => s.isTraversing);
  const { startTraversal } = useTraversal();

  const [showAllHs, setShowAllHs] = useState(false);

  if (isLoading || !nodeDetail) {
    return (
      <div className="node-detail-panel loading">
        <button className="np-close" onClick={clearSelection} type="button">
          ×
        </button>
        <p className="muted">Loading node…</p>
      </div>
    );
  }

  const hsToShow = showAllHs
    ? nodeDetail.hs_codes || []
    : (nodeDetail.hs_codes || []).slice(0, 6);

  const atMaxDepth = (nodeDetail.tier || 0) >= selectedDepth;
  const canExpand = !atMaxDepth && !isTraversing;

  const onExpand = () => {
    if (!canExpand) return;
    startTraversal({
      company_name: nodeDetail.normalized_name || nodeDetail.raw_name,
      hs6_codes: nodeDetail.hs_codes || [],
      max_depth: 1,
      mode: 'append',
    });
  };

  const cyFocus = (id) => {
    const cy = window.__ATLAS_CY__;
    if (!cy) return;
    const el = cy.getElementById(id);
    if (el && !el.empty()) {
      cy.animate({ center: { eles: el }, zoom: 1.5 }, { duration: 400 });
    }
  };

  return (
    <div className="node-detail-panel">
      <header className="np-header">
        <button className="np-close" onClick={clearSelection} type="button">
          ×
        </button>
        <h2 className="np-title">
          {nodeDetail.normalized_name || nodeDetail.raw_name}
        </h2>
        <div className="np-subtitle">
          <span className="np-flag" aria-hidden>
            {countryFlag(nodeDetail.country_code)}
          </span>
          <span className="np-country">{nodeDetail.country_name}</span>
          <span className={`np-tier tier-${nodeDetail.tier}`}>
            Tier {nodeDetail.tier}
          </span>
          <span className={`np-source source-${nodeDetail.source}`}>
            {sourceLabel(nodeDetail.source)}
          </span>
        </div>
      </header>

      <section className="np-summary">
        <div className="np-stat">
          <span className="np-stat-label">Trade volume</span>
          <span className="np-stat-value">
            {formatVolume(nodeDetail.trade_volume_usd)}
          </span>
        </div>
        <div className="np-stat">
          <span className="np-stat-label">HS codes</span>
          <span className="np-stat-value">
            {(nodeDetail.hs_codes || []).length}
          </span>
        </div>
        <div className="np-stat">
          <span className="np-stat-label">Suppliers</span>
          <span className="np-stat-value">
            {(nodeDetail.upstream_nodes || []).length}
          </span>
        </div>
        <div className="np-stat">
          <span className="np-stat-label">Buyers</span>
          <span className="np-stat-value">
            {(nodeDetail.downstream_nodes || []).length}
          </span>
        </div>
      </section>

      <section className="np-section">
        <h3 className="np-section-title">HS Codes Traded</h3>
        <ul className="np-hs-list">
          {hsToShow.map((hs) => (
            <li key={hs} className="np-hs-item">
              <span className="mono">{hs}</span>
            </li>
          ))}
        </ul>
        {(nodeDetail.hs_codes || []).length > 6 && (
          <button
            className="np-show-more"
            type="button"
            onClick={() => setShowAllHs((v) => !v)}
          >
            {showAllHs
              ? 'Show less'
              : `Show ${nodeDetail.hs_codes.length - 6} more`}
          </button>
        )}
      </section>

      <section className="np-section">
        <h3 className="np-section-title">Upstream Suppliers</h3>
        <div className="np-node-list">
          {(nodeDetail.upstream_nodes || []).length === 0 && (
            <p className="muted">No known suppliers.</p>
          )}
          {(nodeDetail.upstream_nodes || []).map((n) => {
            const edge = (nodeDetail.upstream_edges || []).find(
              (e) => e.source_id === n.id,
            );
            return (
              <NodeCard
                key={n.id}
                node={n}
                edge={edge}
                onSelect={() => {
                  setSelectedNode(n.id);
                  cyFocus(n.id);
                }}
              />
            );
          })}
        </div>
      </section>

      <section className="np-section">
        <h3 className="np-section-title">Downstream Buyers</h3>
        <div className="np-node-list">
          {(nodeDetail.downstream_nodes || []).length === 0 && (
            <p className="muted">No known buyers.</p>
          )}
          {(nodeDetail.downstream_nodes || []).map((n) => {
            const edge = (nodeDetail.downstream_edges || []).find(
              (e) => e.target_id === n.id,
            );
            return (
              <NodeCard
                key={n.id}
                node={n}
                edge={edge}
                onSelect={() => {
                  setSelectedNode(n.id);
                  cyFocus(n.id);
                }}
              />
            );
          })}
        </div>
      </section>

      <footer className="np-footer">
        <button
          className="np-expand-btn"
          type="button"
          onClick={onExpand}
          disabled={!canExpand}
          title={
            atMaxDepth
              ? 'This node is already at max depth'
              : isTraversing
              ? 'Wait for current traversal to finish'
              : ''
          }
        >
          Trace Deeper From This Node
        </button>
      </footer>
    </div>
  );
}
