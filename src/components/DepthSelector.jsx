import { useStore } from '../store/useStore';

const OPTIONS = [
  { value: 1, label: 'Direct suppliers only — fast' },
  { value: 2, label: 'Suppliers of suppliers — recommended' },
  { value: 3, label: 'Full upstream chain — slower' },
];

export default function DepthSelector() {
  const selectedDepth = useStore((s) => s.selectedDepth);
  const setDepth = useStore((s) => s.setDepth);

  return (
    <div className="depth-selector">
      <label className="depth-label">Traversal Depth</label>
      <div className="depth-options">
        {OPTIONS.map((o) => (
          <button
            key={o.value}
            type="button"
            className={`depth-btn${selectedDepth === o.value ? ' active' : ''}`}
            onClick={() => setDepth(o.value)}
          >
            <span className="depth-value">{o.value}</span>
            <span className="depth-explainer">{o.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
