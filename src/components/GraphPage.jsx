import { useEffect, useMemo, useRef } from 'react';
import { useParams, useSearchParams, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { useStore } from '../store/useStore';
import { useTraversal } from '../hooks/useTraversal';
import { getCachedGraph } from '../api/endpoints';
import GraphControls from './GraphControls';
import GraphView from './GraphView';
import MapView from './MapView';
import TraversalLog from './TraversalLog';
import NodeDetailPanel from './NodeDetailPanel';
import EdgeTooltip from './EdgeTooltip';
import LoadingSkeleton from './LoadingSkeleton';

export default function GraphPage() {
  const { companySlug } = useParams();
  const [params] = useSearchParams();
  const isCached = params.get('cached') === '1';
  const navigate = useNavigate();

  const currentCompany = useStore((s) => s.currentCompany);
  const searchResult = useStore((s) => s.searchResult);
  const selectedHsn = useStore((s) => s.selectedHsn);
  const selectedDepth = useStore((s) => s.selectedDepth);
  const setGraph = useStore((s) => s.setGraph);
  const clearTraversal = useStore((s) => s.clearTraversal);
  const clearGraph = useStore((s) => s.clearGraph);
  const isTraversing = useStore((s) => s.isTraversing);
  const graphNodes = useStore((s) => s.graphNodes);
  const selectedNodeId = useStore((s) => s.selectedNodeId);
  const selectedEdgeId = useStore((s) => s.selectedEdgeId);
  const logPanelCollapsed = useStore((s) => s.logPanelCollapsed);
  const isMobile = useStore((s) => s.isMobile);
  const activeView = useStore((s) => s.activeView);
  const setCurrentCompany = useStore((s) => s.setCurrentCompany);

  const { startTraversal, cancelTraversal } = useTraversal();
  const startedRef = useRef(false);

  // Load cached graph if requested
  const cachedQuery = useQuery({
    queryKey: ['cached-graph', companySlug],
    queryFn: () => getCachedGraph(companySlug),
    enabled: isCached,
  });

  useEffect(() => {
    if (!currentCompany && companySlug) {
      setCurrentCompany({ name: companySlug, slug: companySlug });
    }
  }, [currentCompany, companySlug, setCurrentCompany]);

  // Start fresh traversal or load cache
  useEffect(() => {
    if (startedRef.current) return;

    if (isCached) {
      if (cachedQuery.data) {
        startedRef.current = true;
        clearTraversal();
        clearGraph();
        if (cachedQuery.data.exists && cachedQuery.data.graph) {
          setGraph(
            cachedQuery.data.graph.nodes || [],
            cachedQuery.data.graph.edges || [],
          );
        }
      }
      return;
    }

    // Fresh: require selection; otherwise bounce to home
    if (!searchResult || selectedHsn.length === 0) {
      navigate('/', { replace: true });
      return;
    }
    startedRef.current = true;
    const name = searchResult.resolved_name || searchResult.company_name;
    startTraversal({
      company_name: name,
      hs6_codes: selectedHsn,
      max_depth: selectedDepth,
      mode: 'fresh',
    });
  }, [
    isCached,
    cachedQuery.data,
    searchResult,
    selectedHsn,
    selectedDepth,
    startTraversal,
    clearTraversal,
    clearGraph,
    setGraph,
    navigate,
  ]);

  useEffect(() => {
    return () => cancelTraversal();
  }, [cancelTraversal]);

  const hasNodes = useMemo(
    () => Object.keys(graphNodes).length > 0,
    [graphNodes],
  );

  return (
    <div className="graph-page">
      <header className="graph-page-header">
        <button
          className="brand-link"
          type="button"
          onClick={() => navigate('/')}
        >
          ATLAS
        </button>
        <div className="graph-page-title">
          {currentCompany?.name || companySlug}
        </div>
      </header>

      <div className="graph-page-body">
        <aside
          className={`left-panel${logPanelCollapsed ? ' panel-collapsed' : ''}`}
        >
          <TraversalLog />
        </aside>

        <main className="center-panel">
          <GraphControls />
          <div className="view-stack">
            <div
              className="view-container"
              style={{ display: activeView === 'graph' ? 'block' : 'none' }}
            >
              {!hasNodes && isTraversing && <LoadingSkeleton />}
              <GraphView />
            </div>
            <div
              className="view-container"
              style={{ display: activeView === 'map' ? 'block' : 'none' }}
            >
              <MapView />
            </div>
          </div>
          {isTraversing && (
            <div className="building-badge">Building graph…</div>
          )}
        </main>

        {(selectedNodeId || isMobile) && (
          <aside
            className={`right-panel${isMobile ? ' panel-mobile' : ''}${
              !selectedNodeId ? ' hidden' : ''
            }`}
          >
            <NodeDetailPanel />
          </aside>
        )}
      </div>

      {selectedEdgeId && <EdgeTooltip />}
    </div>
  );
}
