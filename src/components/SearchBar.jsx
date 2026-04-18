import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { searchCompany } from '../api/endpoints';
import { useStore } from '../store/useStore';

export default function SearchBar() {
  const [value, setValue] = useState('');
  const [error, setError] = useState(null);

  const setSearchResult = useStore((s) => s.setSearchResult);
  const setSearchQuery = useStore((s) => s.setSearchQuery);
  const openHsnModal = useStore((s) => s.openHsnModal);
  const clearHsnSelection = useStore((s) => s.clearHsnSelection);

  const mutation = useMutation({
    mutationFn: searchCompany,
    onSuccess: (data) => {
      setSearchResult(data);
      clearHsnSelection();
      openHsnModal();
    },
    onError: (err) => {
      setError(err?.response?.data?.message || err?.message || 'Search failed');
    },
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    const q = value.trim();
    setError(null);
    if (q.length < 2) {
      setError('Please enter at least 2 characters.');
      return;
    }
    setSearchQuery(q);
    mutation.mutate(q);
  };

  return (
    <form className="search-bar" onSubmit={handleSubmit}>
      <div className="search-input-wrap">
        <input
          type="text"
          className="search-input"
          placeholder="Search a company…"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          disabled={mutation.isPending}
          autoFocus
        />
        {mutation.isPending && (
          <span className="search-spinner" aria-label="loading" />
        )}
        <button
          type="submit"
          className="search-submit"
          disabled={mutation.isPending}
        >
          Search
        </button>
      </div>
      <p className="search-hint">Try: Apple Inc, Nike, Pfizer, Tesla</p>
      {error && <p className="search-error">{error}</p>}
    </form>
  );
}
