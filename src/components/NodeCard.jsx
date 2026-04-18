import { countryFlag, formatVolume } from '../utils/format';

export default function NodeCard({ node, edge, onSelect }) {
  const score = edge?.bom_score ?? null;
  const conf = edge?.bom_confidence || 'medium';
  return (
    <button
      type="button"
      className="node-card"
      onClick={onSelect}
    >
      <div className="nc-top">
        <span className="nc-flag" aria-hidden>
          {countryFlag(node.country_code)}
        </span>
        <span className="nc-name">{node.normalized_name || node.raw_name}</span>
        <span className="nc-volume">{formatVolume(node.trade_volume_usd)}</span>
      </div>
      <div className="nc-bottom">
        {edge?.hs6 && <span className="nc-hs6 mono">{edge.hs6}</span>}
        {score != null && (
          <div className={`bom-score-bar confidence-${conf}`}>
            <div
              className="bom-score-fill"
              style={{ width: `${Math.round(score * 100)}%` }}
            />
            <span className="bom-score-value">{score.toFixed(2)}</span>
          </div>
        )}
      </div>
    </button>
  );
}
