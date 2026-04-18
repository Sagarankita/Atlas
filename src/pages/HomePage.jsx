import SearchBar from '../components/SearchBar';
import SearchHistory from '../components/SearchHistory';
import HsnSelector from '../components/HsnSelector';
import { useStore } from '../store/useStore';
import { USE_MOCK } from '../api/mock';

export default function HomePage() {
  const hsnModalOpen = useStore((s) => s.hsnModalOpen);

  return (
    <div className="home-page">
      <header className="home-header">
        <h1 className="brand">atlas</h1>
        <p className="brand-tag">
          Supply Chain Intelligence
          {USE_MOCK && <span className="mock-badge">Mock Data</span>}
        </p>
      </header>

      <main className="home-main">
        <SearchBar />
        <SearchHistory />
      </main>

      {hsnModalOpen && <HsnSelector />}
    </div>
  );
}
