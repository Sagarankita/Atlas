import { create } from 'zustand';

let toastIdCounter = 0;

export const useStore = create((set, get) => ({
  // ---------- Search ----------
  searchQuery: '',
  setSearchQuery: (q) => set({ searchQuery: q }),

  // ---------- HSN Selection ----------
  searchResult: null,
  selectedHsn: [],
  selectedDepth: 2,
  hsnModalOpen: false,
  setSearchResult: (r) => set({ searchResult: r }),
  openHsnModal: () => set({ hsnModalOpen: true }),
  closeHsnModal: () => set({ hsnModalOpen: false }),
  toggleHsnSelection: (hs6) =>
    set((state) => ({
      selectedHsn: state.selectedHsn.includes(hs6)
        ? state.selectedHsn.filter((h) => h !== hs6)
        : [...state.selectedHsn, hs6],
    })),
  selectAllHsn: () =>
    set((state) => ({
      selectedHsn: state.searchResult?.hsn_codes.map((h) => h.hs6) ?? [],
    })),
  clearHsnSelection: () => set({ selectedHsn: [] }),
  setDepth: (d) => set({ selectedDepth: d }),

  // ---------- Graph ----------
  graphNodes: {},
  graphEdges: [],
  addGraphElements: (nodes, edges) =>
    set((state) => ({
      graphNodes: {
        ...state.graphNodes,
        ...Object.fromEntries((nodes || []).map((n) => [n.id, n])),
      },
      graphEdges: [...state.graphEdges, ...(edges || [])],
    })),
  setGraph: (nodes, edges) =>
    set({
      graphNodes: Object.fromEntries((nodes || []).map((n) => [n.id, n])),
      graphEdges: edges || [],
    }),
  clearGraph: () => set({ graphNodes: {}, graphEdges: [] }),

  // ---------- Traversal ----------
  isTraversing: false,
  traversalLogs: [],
  traversalSummary: { nodes: 0, edges: 0, pruned: 0 },
  setTraversing: (v) => set({ isTraversing: v }),
  addLog: (entry) =>
    set((state) => ({ traversalLogs: [...state.traversalLogs, entry] })),
  updateSummary: (s) => set({ traversalSummary: s }),
  clearTraversal: () =>
    set({
      traversalLogs: [],
      traversalSummary: { nodes: 0, edges: 0, pruned: 0 },
    }),

  // ---------- Current company context ----------
  currentCompany: null, // { name, slug }
  setCurrentCompany: (c) => set({ currentCompany: c }),

  // ---------- UI ----------
  selectedNodeId: null,
  selectedEdgeId: null,
  edgeTooltipPos: null, // { x, y }
  activeView: 'graph',
  tierVisibility: { 1: true, 2: true, 3: true },
  edgeConfidenceFilter: 'all',
  logPanelCollapsed: false,
  isMobile: false,

  setSelectedNode: (id) => set({ selectedNodeId: id, selectedEdgeId: null }),
  setSelectedEdge: (id, pos) =>
    set({ selectedEdgeId: id, edgeTooltipPos: pos, selectedNodeId: null }),
  clearSelection: () =>
    set({ selectedNodeId: null, selectedEdgeId: null, edgeTooltipPos: null }),
  setActiveView: (v) => set({ activeView: v }),
  toggleTierVisibility: (tier) =>
    set((state) => ({
      tierVisibility: {
        ...state.tierVisibility,
        [tier]: !state.tierVisibility[tier],
      },
    })),
  setEdgeFilter: (f) => set({ edgeConfidenceFilter: f }),
  toggleLogPanel: () =>
    set((state) => ({ logPanelCollapsed: !state.logPanelCollapsed })),
  setIsMobile: (v) => set({ isMobile: v }),

  // ---------- Toasts ----------
  toasts: [],
  showToast: (message, type = 'info', duration = 4000) => {
    const id = ++toastIdCounter;
    set((state) => ({
      toasts: [...state.toasts, { id, message, type, duration }].slice(-3),
    }));
    if (duration > 0) {
      setTimeout(() => get().dismissToast(id), duration);
    }
    return id;
  },
  dismissToast: (id) =>
    set((state) => ({ toasts: state.toasts.filter((t) => t.id !== id) })),
}));
