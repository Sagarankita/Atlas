import { useStore } from '../store/useStore';

export default function GraphControls() {
  const tierVisibility = useStore((s) => s.tierVisibility);
  const toggleTierVisibility = useStore((s) => s.toggleTierVisibility);
  const edgeConfidenceFilter = useStore((s) => s.edgeConfidenceFilter);
  const setEdgeFilter = useStore((s) => s.setEdgeFilter);
  const activeView = useStore((s) => s.activeView);
  const setActiveView = useStore((s) => s.setActiveView);
  const currentCompany = useStore((s) => s.currentCompany);

  const fit = () => window.__ATLAS_CY__?.fit(undefined, 40);

  const resetLayout = () => {
    const cy = window.__ATLAS_CY__;
    if (!cy) return;
    cy.layout({
      name: 'concentric',
      concentric: (n) => 10 - (n.data('tier') || 0),
      levelWidth: () => 1,
      padding: 80,
      animate: true,
      animationDuration: 600,
    }).run();
  };

  const exportPng = async () => {
    const cy = window.__ATLAS_CY__;
    if (!cy) return;
    const blob = cy.png({ output: 'blob', bg: 'transparent', scale: 2 });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `supply-chain-${currentCompany?.slug || 'graph'}.png`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div className="graph-controls">
      <div className="ctl-group">
        <button className="ctl-btn" type="button" onClick={fit}>
          Fit Graph
        </button>
        <button className="ctl-btn" type="button" onClick={resetLayout}>
          Reset Layout
        </button>
      </div>

      <div className="ctl-group">
        <span className="ctl-label">Tiers:</span>
        {[1, 2, 3].map((t) => (
          <button
            key={t}
            type="button"
            className={`ctl-tier${tierVisibility[t] ? ' active' : ''}`}
            onClick={() => toggleTierVisibility(t)}
          >
            T{t}
          </button>
        ))}
      </div>

      <div className="ctl-group">
        <label className="ctl-label" htmlFor="edge-filter">
          Edges:
        </label>
        <select
          id="edge-filter"
          className="ctl-select"
          value={edgeConfidenceFilter}
          onChange={(e) => setEdgeFilter(e.target.value)}
        >
          <option value="all">All edges</option>
          <option value="high_medium">High &amp; Medium</option>
          <option value="high">High only</option>
        </select>
      </div>

      <div className="ctl-group">
        <button
          className={`ctl-view${activeView === 'graph' ? ' active' : ''}`}
          type="button"
          onClick={() => setActiveView('graph')}
        >
          Graph
        </button>
        <button
          className={`ctl-view${activeView === 'map' ? ' active' : ''}`}
          type="button"
          onClick={() => setActiveView('map')}
        >
          Map
        </button>
      </div>

      <div className="ctl-group">
        <button className="ctl-btn" type="button" onClick={exportPng}>
          Export PNG
        </button>
      </div>
    </div>
  );
}
