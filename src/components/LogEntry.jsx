import { truncate } from '../utils/format';

const ACTION_ICONS = {
  found: '✓',
  pruned: '✗',
  cached: '⟳',
  normalizing: '⟳',
  expanded: '↗',
};

export default function LogEntry({ entry }) {
  const icon = ACTION_ICONS[entry.action] || '•';
  return (
    <div className={`log-entry action-${entry.action}`}>
      <span className={`tier-badge tier-${entry.tier}`}>T{entry.tier}</span>
      <span className={`log-icon icon-${entry.action}`}>{icon}</span>
      <span className="log-company" title={entry.company}>
        {truncate(entry.company, 24)}
      </span>
      <span className="log-hs6 mono">{entry.hs6}</span>
      <span className="log-reason" title={entry.reason}>
        {truncate(entry.reason, 40)}
      </span>
      {entry.bom_score != null && (
        <span className="log-bom">{Number(entry.bom_score).toFixed(2)}</span>
      )}
    </div>
  );
}
