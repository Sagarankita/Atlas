/* ============================================================
   atlas — Cytoscape stylesheet (exported constant)
   Swiss Monospace tier/edge visual language.
   ============================================================ */

export const CY_STYLE = [
  // ---------- Nodes (base) ----------
  {
    selector: 'node',
    css: {
      shape: 'ellipse',
      'background-color': '#EDEBE5',
      'border-color': '#8C8A83',
      'border-width': 1,
      width: 28,
      height: 28,
      label: 'data(label)',
      'font-family': 'IBM Plex Mono, monospace',
      'font-size': 9,
      'font-weight': 400,
      color: '#1A1916',
      'text-valign': 'bottom',
      'text-halign': 'center',
      'text-margin-y': 6,
      'text-wrap': 'ellipsis',
      'text-max-width': 80,
      'min-zoomed-font-size': 6,
      'transition-property': 'opacity, border-width, border-color, background-color',
      'transition-duration': '150ms',
      'transition-timing-function': 'linear',
    },
  },

  // ---------- Tier 0 (anchor) ----------
  {
    selector: 'node[tier = 0]',
    css: {
      width: 52,
      height: 52,
      'background-color': '#EAF1FB',
      'border-color': '#1A5EA8',
      'border-width': 2,
      'font-weight': 500,
      'font-size': 10,
    },
  },

  // ---------- Tier 1 ----------
  {
    selector: 'node[tier = 1]',
    css: {
      width: 40,
      height: 40,
      'background-color': '#E3F3EE',
      'border-color': '#1A8A65',
      'border-width': 1.5,
    },
  },

  // ---------- Tier 2 ----------
  {
    selector: 'node[tier = 2]',
    css: {
      width: 34,
      height: 34,
      'background-color': '#FBF2E0',
      'border-color': '#B8860B',
      'border-width': 1,
    },
  },

  // ---------- Tier 3+ ----------
  {
    selector: 'node[tier >= 3]',
    css: {
      width: 28,
      height: 28,
      'background-color': '#EDEBE5',
      'border-color': '#8C8A83',
      'border-width': 1,
    },
  },

  // ---------- States ----------
  {
    selector: 'node.highlighted',
    css: {
      'border-width': 3,
      'border-color': '#1A1916',
      opacity: 1,
      'z-index': 10,
    },
  },
  {
    selector: 'node.dimmed',
    css: { opacity: 0.2 },
  },
  {
    selector: 'node:selected',
    css: {
      'border-width': 3,
      'border-color': '#1A1916',
    },
  },
  {
    selector: 'node.risk',
    css: {
      'border-color': '#C0392B',
      'border-width': 3,
    },
  },

  // ---------- Edges ----------
  {
    selector: 'edge',
    css: {
      width: 1,
      'line-color': '#AEAB9F',
      'curve-style': 'bezier',
      'target-arrow-shape': 'triangle',
      'target-arrow-color': '#AEAB9F',
      'target-arrow-fill': 'hollow',
      'arrow-scale': 0.9,
      opacity: 0.85,
      'transition-property': 'opacity, width, line-color',
      'transition-duration': '150ms',
      'transition-timing-function': 'linear',
    },
  },
  {
    selector: 'edge[bom_confidence = "high"]',
    css: {
      'line-color': '#2A6B3C',
      'target-arrow-color': '#2A6B3C',
      width: 1,
      'line-style': 'solid',
    },
  },
  {
    selector: 'edge[bom_confidence = "medium"]',
    css: {
      'line-color': '#B8860B',
      'target-arrow-color': '#B8860B',
      width: 1,
      'line-style': 'solid',
    },
  },
  {
    selector: 'edge[bom_confidence = "low"]',
    css: {
      'line-color': '#9C9A93',
      'target-arrow-color': '#9C9A93',
      width: 0.5,
      'line-style': 'dashed',
      'line-dash-pattern': [4, 4],
    },
  },
  {
    selector: 'edge.highlighted',
    css: {
      'line-color': '#1A1916',
      'target-arrow-color': '#1A1916',
      width: 1.5,
      opacity: 1,
      'z-index': 9,
    },
  },
  {
    selector: 'edge.dimmed',
    css: { opacity: 0.1 },
  },
  {
    selector: 'edge[?is_pruned]',
    css: { opacity: 0.25, 'line-style': 'dashed' },
  },
];

export const CY_LAYOUT = {
  name: 'concentric',
  concentric: (node) => 10 - (node.data('tier') || 0),
  levelWidth: () => 1,
  padding: 80,
  animate: true,
  animationDuration: 600,
  animationEasing: 'ease-in-out',
};
