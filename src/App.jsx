import { useEffect } from 'react';
import { Routes, Route } from 'react-router-dom';
import HomePage from './pages/HomePage';
import GraphPage from './components/GraphPage';
import Toast from './components/Toast';
import { useStore } from './store/useStore';

export default function App() {
  const setIsMobile = useStore((s) => s.setIsMobile);

  useEffect(() => {
    const check = () => setIsMobile(window.innerWidth < 1024);
    check();
    window.addEventListener('resize', check);
    return () => window.removeEventListener('resize', check);
  }, [setIsMobile]);

  return (
    <div className="atlas-app">
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/graph/:companySlug" element={<GraphPage />} />
      </Routes>
      <Toast />
    </div>
  );
}
