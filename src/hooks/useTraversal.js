import { useCallback, useEffect, useRef } from 'react';
import { useStore } from '../store/useStore';
import { traverseStream } from '../api/traverseStream';

export function useTraversal() {
  const streamRef = useRef(null);

  const addLog = useStore((s) => s.addLog);
  const addGraphElements = useStore((s) => s.addGraphElements);
  const updateSummary = useStore((s) => s.updateSummary);
  const clearTraversal = useStore((s) => s.clearTraversal);
  const clearGraph = useStore((s) => s.clearGraph);
  const setTraversing = useStore((s) => s.setTraversing);
  const showToast = useStore((s) => s.showToast);
  const isTraversing = useStore((s) => s.isTraversing);

  const startTraversal = useCallback(
    ({ company_name, hs6_codes, max_depth, mode = 'fresh' }) => {
      // Cancel any existing stream
      if (streamRef.current) {
        try {
          streamRef.current.cancel();
        } catch (_) {}
        streamRef.current = null;
      }

      if (mode === 'fresh') {
        clearTraversal();
        clearGraph();
      }

      setTraversing(true);

      // Track running summary locally
      const summary = { ...useStore.getState().traversalSummary };

      streamRef.current = traverseStream(
        { company_name, hs6_codes, max_depth },
        {
          onLog: (entry) => {
            addLog(entry);
            if (entry?.action === 'found') {
              // Tracked when nodes actually arrive via graph_update
            } else if (entry?.action === 'pruned') {
              summary.pruned = (summary.pruned || 0) + 1;
              updateSummary({ ...summary });
            }
          },
          onGraphUpdate: ({ new_nodes = [], new_edges = [] }) => {
            addGraphElements(new_nodes, new_edges);
            summary.nodes = (summary.nodes || 0) + new_nodes.length;
            summary.edges = (summary.edges || 0) + new_edges.length;
            updateSummary({ ...summary });
          },
          onComplete: (data) => {
            setTraversing(false);
            updateSummary({
              nodes: data?.total_nodes ?? summary.nodes,
              edges: data?.total_edges ?? summary.edges,
              pruned: data?.pruned_count ?? summary.pruned,
            });
            showToast(
              `Graph complete — ${data?.total_nodes ?? summary.nodes} nodes, ${
                data?.total_edges ?? summary.edges
              } edges, ${data?.pruned_count ?? summary.pruned} relationships pruned`,
              'success',
            );
          },
          onError: (err) => {
            setTraversing(false);
            showToast(
              `Traversal error: ${err?.message || 'unknown'}`,
              'error',
            );
          },
          onDone: () => {
            setTraversing(false);
          },
        },
      );
    },
    [
      addGraphElements,
      addLog,
      clearGraph,
      clearTraversal,
      setTraversing,
      showToast,
      updateSummary,
    ],
  );

  const cancelTraversal = useCallback(() => {
    if (streamRef.current) {
      try {
        streamRef.current.cancel();
      } catch (_) {}
      streamRef.current = null;
    }
    setTraversing(false);
  }, [setTraversing]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (streamRef.current) {
        try {
          streamRef.current.cancel();
        } catch (_) {}
        streamRef.current = null;
      }
    };
  }, []);

  return { startTraversal, cancelTraversal, isActive: isTraversing };
}
