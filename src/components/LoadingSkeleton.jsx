import { useStore } from '../store/useStore';

export default function LoadingSkeleton() {
  const logs = useStore((s) => s.traversalLogs);
  const isTraversing = useStore((s) => s.isTraversing);

  // Detect which phase we're in based on last log entry
  const lastLog = logs[logs.length - 1];
  const phase = lastLog?.action;
  const reason = lastLog?.reason || '';

  // Phase labels
  let statusLine = 'Connecting to trade data…';
  let subLine = 'Fetching supply chain partner data from UN Comtrade';
  if (logs.length === 0 && isTraversing) {
    statusLine = 'Connecting to trade data…';
    subLine = 'Starting traversal engine';
  } else if (phase === 'normalizing') {
    statusLine = 'Loading trade data…';
    subLine = reason || 'Pre-fetching import partner data';
  } else if (phase === 'found' && reason.includes('trade data ready')) {
    statusLine = 'Building supply chain graph…';
    subLine = reason;
  } else if (phase === 'resolving_tier') {
    statusLine = 'Resolving tier 1 suppliers…';
    subLine = reason || 'Querying partner countries';
  } else if (phase === 'found') {
    statusLine = 'Graph growing…';
    subLine = `Found: ${lastLog?.company || ''}`;
  }

  const nodes = Array.from({ length: 8 });
  return (
    <div className="graph-skeleton" aria-label="Loading graph">
      <div className="skeleton-center skeleton-node" />
      <div className="skeleton-ring">
        {nodes.map((_, i) => (
          <div
            key={i}
            className="skeleton-node skeleton-ring-node"
            style={{
              transform: `rotate(${(i * 360) / nodes.length}deg) translate(120px) rotate(-${
                (i * 360) / nodes.length
              }deg)`,
              animationDelay: `${i * 0.1}s`,
            }}
          />
        ))}
      </div>
      <div className="skeleton-status">
        <p className="skeleton-label">{statusLine}</p>
        {subLine && <p className="skeleton-sublabel">{subLine}</p>}
        <div className="skeleton-progress">
          <div className="skeleton-progress-bar" />
        </div>
      </div>
    </div>
  );
}
