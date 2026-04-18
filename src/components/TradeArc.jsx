import { Polyline } from 'react-leaflet';

function getArcPoints(from, to, numPoints = 16) {
  const points = [];
  for (let i = 0; i <= numPoints; i++) {
    const t = i / numPoints;
    const lat = from[0] + (to[0] - from[0]) * t + Math.sin(Math.PI * t) * 20;
    const lng = from[1] + (to[1] - from[1]) * t;
    points.push([lat, lng]);
  }
  return points;
}

export default function TradeArc({ from, to, confidence = 'medium' }) {
  const points = getArcPoints(from, to);
  return (
    <Polyline
      positions={points}
      className={`trade-arc confidence-${confidence}`}
      pathOptions={{ weight: 1.5, opacity: 0.8 }}
    />
  );
}
