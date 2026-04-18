import { useEffect, useRef } from 'react';
import { useStore } from '../store/useStore';

/**
 * Keeps a Cytoscape instance (provided via ref) synchronized with Zustand graph state.
 * - Adds new elements incrementally via cy.add()
 * - Applies tier visibility + edge confidence filter
 * - Highlights selected node neighborhood
 */
export function useGraphSync(cyRef) {
  const graphNodes = useStore((s) => s.graphNodes);
  const graphEdges = useStore((s) => s.graphEdges);
  const tierVisibility = useStore((s) => s.tierVisibility);
  const edgeConfidenceFilter = useStore((s) => s.edgeConfidenceFilter);
  const selectedNodeId = useStore((s) => s.selectedNodeId);

  const knownIdsRef = useRef(new Set());
  const lastNodeCountRef = useRef(0);

  // Sync new elements incrementally
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;

    const known = knownIdsRef.current;
    const newElements = [];

    for (const node of Object.values(graphNodes)) {
      if (!known.has(node.id)) {
        known.add(node.id);
        newElements.push({
          group: 'nodes',
          data: {
            id: node.id,
            label: node.normalized_name,
            tier: node.tier,
            country_code: node.country_code,
            country_name: node.country_name,
            trade_volume_usd: node.trade_volume_usd,
            hs_codes: (node.hs_codes || []).join(','),
            source: node.source,
          },
        });
      }
    }

    for (const edge of graphEdges) {
      if (!known.has(edge.id)) {
        known.add(edge.id);
        newElements.push({
          group: 'edges',
          data: {
            id: edge.id,
            source: edge.source_id,
            target: edge.target_id,
            hs6: edge.hs6,
            hs_description: edge.hs_description,
            bom_score: edge.bom_score,
            bom_confidence: edge.bom_confidence,
            volume_usd: edge.volume_usd,
            year: edge.year,
            is_pruned: !!edge.is_pruned,
          },
        });
      }
    }

    if (newElements.length > 0) {
      cy.add(newElements);
      const nodeCount = cy.nodes().length;
      // Re-layout when node count grows significantly (>20% new)
      if (
        nodeCount - lastNodeCountRef.current >
        Math.max(3, lastNodeCountRef.current * 0.2)
      ) {
        cy.layout({
          name: 'concentric',
          concentric: (n) => 10 - (n.data('tier') || 0),
          levelWidth: () => 1,
          padding: 80,
          animate: true,
          animationDuration: 400,
        }).run();
        lastNodeCountRef.current = nodeCount;
      }
    }
  }, [graphNodes, graphEdges, cyRef]);

  // Tier visibility
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    for (const tier of [1, 2, 3]) {
      const sel = cy.nodes(`[tier = ${tier}]`);
      if (tierVisibility[tier]) sel.show();
      else sel.hide();
    }
  }, [tierVisibility, cyRef, graphNodes]);

  // Edge confidence filter
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.edges().forEach((e) => {
      const c = e.data('bom_confidence');
      let visible = true;
      if (edgeConfidenceFilter === 'high_medium') visible = c !== 'low';
      else if (edgeConfidenceFilter === 'high') visible = c === 'high';
      if (visible) e.show();
      else e.hide();
    });
  }, [edgeConfidenceFilter, cyRef, graphEdges]);

  // Selection highlighting
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.elements().removeClass('highlighted dimmed');
    if (!selectedNodeId) return;
    const node = cy.getElementById(selectedNodeId);
    if (!node || node.empty()) return;
    const neighborhood = node.closedNeighborhood();
    cy.elements().not(neighborhood).addClass('dimmed');
    neighborhood.addClass('highlighted');
  }, [selectedNodeId, cyRef, graphNodes, graphEdges]);

  const resetKnown = () => {
    knownIdsRef.current = new Set();
    lastNodeCountRef.current = 0;
  };

  return { resetKnown };
}
