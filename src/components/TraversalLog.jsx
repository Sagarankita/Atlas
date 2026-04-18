import { useEffect, useRef } from 'react';
import { useStore } from '../store/useStore';
import LogEntry from './LogEntry';

export default function TraversalLog() {
  const logs = useStore((s) => s.traversalLogs);
  const summary = useStore((s) => s.traversalSummary);
  const collapsed = useStore((s) => s.logPanelCollapsed);
  const toggleLogPanel = useStore((s) => s.toggleLogPanel);
  const isTraversing = useStore((s) => s.isTraversing);

  const listRef = useRef(null);
  useEffect(() => {
    if (!listRef.current) return;
    listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [logs.length]);

  return (
    <div className="traversal-log">
      <header className="log-header">
        <h3 className="log-title">
          Traversal Log
          <span className="log-counter">{logs.length} events</span>
          {isTraversing && <span className="live-dot" aria-label="live" />}
        </h3>
        <button
          className="log-toggle"
          type="button"
          onClick={toggleLogPanel}
          aria-label={collapsed ? 'Expand log' : 'Collapse log'}
        >
          {collapsed ? '▸' : '▾'}
        </button>
      </header>

      {!collapsed && (
        <div className="log-list" ref={listRef}>
          {logs.map((entry, i) => (
            <LogEntry key={i} entry={entry} />
          ))}
          {logs.length === 0 && isTraversing && (
            <p className="log-empty muted log-connecting">
              <span className="log-connect-dot" />
              Connecting to traversal stream…
            </p>
          )}
          {logs.length === 0 && !isTraversing && (
            <p className="log-empty muted">No traversal events yet.</p>
          )}
        </div>
      )}

      <footer className="log-summary">
        <span>Nodes: {summary.nodes}</span>
        <span>|</span>
        <span>Edges: {summary.edges}</span>
        <span>|</span>
        <span>Pruned: {summary.pruned}</span>
      </footer>
    </div>
  );
}
