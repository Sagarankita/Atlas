import { useEffect, useRef } from 'react';
import cytoscape from 'cytoscape';
import { useStore } from '../store/useStore';
import { useGraphSync } from '../hooks/useGraphSync';
import { useTraversal } from '../hooks/useTraversal';

export default function GraphView() {
  const containerRef = useRef(null);
  const cyRef = useRef(null);

  const setSelectedNode = useStore((s) => s.setSelectedNode);
  const setSelectedEdge = useStore((s) => s.setSelectedEdge);
  const clearSelection = useStore((s) => s.clearSelection);
  const showToast = useStore((s) => s.showToast);
  const selectedDepth = useStore((s) => s.selectedDepth);
  const graphNodesMap = useStore.getState().graphNodes;

  const { startTraversal } = useTraversal();

  // Expose cyRef for other modules (e.g. export)
  useEffect(() => {
    window.__ATLAS_CY__ = null;
    if (!containerRef.current) return;

    const cy = cytoscape({
      container: containerRef.current,
      elements: [],
      style: [
        { selector: 'node', css: { label: 'data(label)' } },
        { selector: 'node[tier = 0]', css: {} },
        { selector: 'node[tier = 1]', css: {} },
        { selector: 'node[tier = 2]', css: {} },
        { selector: 'node[tier >= 3]', css: {} },
        { selector: 'node.highlighted', css: {} },
        { selector: 'node.dimmed', css: {} },
        { selector: 'edge[bom_confidence = "high"]', css: {} },
        { selector: 'edge[bom_confidence = "medium"]', css: {} },
        { selector: 'edge[bom_confidence = "low"]', css: {} },
        { selector: 'edge.highlighted', css: {} },
        { selector: 'edge.dimmed', css: {} },
      ],
      layout: {
        name: 'concentric',
        concentric: (node) => 10 - (node.data('tier') || 0),
        levelWidth: () => 1,
        padding: 80,
        animate: true,
        animationDuration: 600,
      },
      userZoomingEnabled: true,
      userPanningEnabled: true,
      boxSelectionEnabled: false,
    });

    cyRef.current = cy;
    window.__ATLAS_CY__ = cy;

    // Event: tap node
    cy.on('tap', 'node', (evt) => {
      const node = evt.target;
      setSelectedNode(node.id());
    });

    // Event: tap edge
    cy.on('tap', 'edge', (evt) => {
      const edge = evt.target;
      const rb = edge.renderedMidpoint();
      const rect = cy.container().getBoundingClientRect();
      setSelectedEdge(edge.id(), {
        x: rect.left + rb.x,
        y: rect.top + rb.y,
      });
    });

    // Event: dbltap node
    cy.on('dbltap', 'node', (evt) => {
      const node = evt.target;
      const tier = node.data('tier') || 0;
      if (tier >= selectedDepth + 2) {
        showToast('Maximum depth reached', 'info');
        return;
      }
      const storeState = useStore.getState();
      const nodeData = storeState.graphNodes[node.id()];
      if (!nodeData) return;
      startTraversal({
        company_name: nodeData.normalized_name || nodeData.raw_name,
        hs6_codes: nodeData.hs_codes || [],
        max_depth: 1,
        mode: 'append',
      });
    });

    // Background tap clears selection
    cy.on('tap', (evt) => {
      if (evt.target === cy) {
        clearSelection();
      }
    });

    // Resize handling
    const ro = new ResizeObserver(() => cy.resize());
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      cy.destroy();
      cyRef.current = null;
      window.__ATLAS_CY__ = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useGraphSync(cyRef);

  return <div ref={containerRef} className="cy-container" />;
}
