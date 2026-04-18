import { useMemo } from 'react';
import { MapContainer, TileLayer, CircleMarker, Tooltip } from 'react-leaflet';
import { useStore } from '../store/useStore';
import TradeArc from './TradeArc';

export default function MapView() {
  const graphNodes = useStore((s) => s.graphNodes);
  const graphEdges = useStore((s) => s.graphEdges);
  const tierVisibility = useStore((s) => s.tierVisibility);
  const edgeConfidenceFilter = useStore((s) => s.edgeConfidenceFilter);
  const setSelectedNode = useStore((s) => s.setSelectedNode);

  const visibleNodes = useMemo(() => {
    return Object.values(graphNodes).filter((n) => {
      if (n.tier === 0) return true;
      return tierVisibility[n.tier] ?? true;
    });
  }, [graphNodes, tierVisibility]);

  const visibleEdges = useMemo(() => {
    return graphEdges.filter((e) => {
      if (e.is_pruned) return false;
      if (edgeConfidenceFilter === 'high_medium' && e.bom_confidence === 'low')
        return false;
      if (edgeConfidenceFilter === 'high' && e.bom_confidence !== 'high')
        return false;
      const src = graphNodes[e.source_id];
      const tgt = graphNodes[e.target_id];
      if (!src || !tgt) return false;
      if (src.tier !== 0 && tierVisibility[src.tier] === false) return false;
      if (tgt.tier !== 0 && tierVisibility[tgt.tier] === false) return false;
      return true;
    });
  }, [graphEdges, graphNodes, tierVisibility, edgeConfidenceFilter]);

  return (
    <div className="map-view">
      <MapContainer
        center={[20, 0]}
        zoom={2}
        style={{ height: '100%', width: '100%' }}
        zoomControl={true}
        worldCopyJump
      >
        <TileLayer
          url="https://tiles.stadiamaps.com/tiles/alidade_smooth/{z}/{x}/{y}{r}.png"
          attribution="&copy; Stadia Maps &copy; OpenMapTiles &copy; OpenStreetMap"
        />

        {visibleEdges.map((edge) => {
          const from = graphNodes[edge.source_id];
          const to = graphNodes[edge.target_id];
          if (!from || !to) return null;
          return (
            <TradeArc
              key={edge.id}
              from={[from.lat, from.lng]}
              to={[to.lat, to.lng]}
              confidence={edge.bom_confidence}
            />
          );
        })}

        {visibleNodes.map((node) => {
          const radius = Math.max(
            6,
            Math.min(24, Math.log10((node.trade_volume_usd || 0) + 1) * 4),
          );
          return (
            <CircleMarker
              key={node.id}
              center={[node.lat, node.lng]}
              radius={radius}
              pathOptions={{ className: `map-node tier-${node.tier}` }}
              eventHandlers={{
                click: () => setSelectedNode(node.id),
              }}
            >
              <Tooltip permanent={node.tier === 0} direction="top">
                {node.normalized_name}, {node.country_name}
              </Tooltip>
            </CircleMarker>
          );
        })}
      </MapContainer>
    </div>
  );
}
