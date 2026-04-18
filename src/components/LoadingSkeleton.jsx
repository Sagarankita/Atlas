export default function LoadingSkeleton() {
  // Ring of placeholder nodes with connecting lines — pure markup,
  // styling handled by the SwissMinimal theme CSS later.
  const nodes = Array.from({ length: 8 });
  return (
    <div className="graph-skeleton" aria-label="Loading graph">
      <div className="skeleton-center skeleton-node" />
      <div className="skeleton-ring">
        {nodes.map((_, i) => (
          <div
            key={i}
            className="skeleton-node skeleton-ring-node"
            style={{
              transform: `rotate(${(i * 360) / nodes.length}deg) translate(120px) rotate(-${
                (i * 360) / nodes.length
              }deg)`,
            }}
          />
        ))}
      </div>
      <p className="skeleton-label">Building graph…</p>
    </div>
  );
}
