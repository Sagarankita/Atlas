import { useMemo } from 'react';
import { useStore } from '../store/useStore';
import { formatVolume } from '../utils/format';

export default function EdgeTooltip() {
  const edgeId = useStore((s) => s.selectedEdgeId);
  const pos = useStore((s) => s.edgeTooltipPos);
  const edges = useStore((s) => s.graphEdges);
  const nodes = useStore((s) => s.graphNodes);
  const clearSelection = useStore((s) => s.clearSelection);

  const edge = useMemo(
    () => edges.find((e) => e.id === edgeId),
    [edges, edgeId],
  );
  if (!edge || !pos) return null;

  const src = nodes[edge.source_id];
  const tgt = nodes[edge.target_id];
  const conf = edge.bom_confidence || 'medium';
  const score = edge.bom_score ?? 0;

  return (
    <div
      className="edge-tooltip"
      style={{ left: pos.x, top: pos.y }}
      onClick={(e) => e.stopPropagation()}
    >
      <button className="et-close" type="button" onClick={clearSelection}>
        ×
      </button>
      <div className="et-hs6 mono">{edge.hs6}</div>
      <div className="et-desc">{edge.hs_description}</div>
      <div className={`bom-score-bar confidence-${conf}`}>
        <div
          className="bom-score-fill"
          style={{ width: `${Math.round(score * 100)}%` }}
        />
        <span className="bom-score-value">{Number(score).toFixed(2)}</span>
      </div>
      <div className="et-row">
        <span>Volume:</span>
        <span>{formatVolume(edge.volume_usd)}</span>
      </div>
      <div className="et-row">
        <span>Year:</span>
        <span>{edge.year}</span>
      </div>
      <div className="et-flow">
        <span>{src?.normalized_name || edge.source_id}</span>
        <span className="et-arrow">→</span>
        <span>{tgt?.normalized_name || edge.target_id}</span>
      </div>
    </div>
  );
}
