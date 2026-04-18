import { useNavigate } from 'react-router-dom';
import { useStore } from '../store/useStore';
import HsnTable from './HsnTable';
import DepthSelector from './DepthSelector';
import { slugify } from '../utils/format';

export default function HsnSelector() {
  const navigate = useNavigate();
  const searchResult = useStore((s) => s.searchResult);
  const selectedHsn = useStore((s) => s.selectedHsn);
  const closeHsnModal = useStore((s) => s.closeHsnModal);
  const setCurrentCompany = useStore((s) => s.setCurrentCompany);

  if (!searchResult) return null;

  const onConfirm = () => {
    if (selectedHsn.length === 0) return;
    const name = searchResult.resolved_name || searchResult.company_name;
    const slug = slugify(name);
    setCurrentCompany({ name, slug });
    closeHsnModal();
    navigate(`/graph/${slug}`);
  };

  return (
    <div
      className="hsn-modal-overlay"
      role="dialog"
      aria-modal="true"
      onClick={(e) => {
        if (e.target === e.currentTarget) closeHsnModal();
      }}
    >
      <div className="hsn-modal">
        <header className="hsn-modal-header">
          <div>
            <div className="hsn-modal-label">Resolved company</div>
            <h2 className="hsn-modal-title">
              {searchResult.resolved_name || searchResult.company_name}
            </h2>
          </div>
          <button
            className="hsn-modal-close"
            onClick={closeHsnModal}
            aria-label="Close"
            type="button"
          >
            ×
          </button>
        </header>

        <HsnTable />

        <DepthSelector />

        <footer className="hsn-modal-footer">
          <button
            className="hsn-confirm"
            onClick={onConfirm}
            disabled={selectedHsn.length === 0}
            type="button"
          >
            Build Supply Chain ({selectedHsn.length} selected)
          </button>
        </footer>
      </div>
    </div>
  );
}
