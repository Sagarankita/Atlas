import { useQuery } from '@tanstack/react-query';
import { getNodeDetail } from '../api/endpoints';
import { useStore } from '../store/useStore';

export function useNodeDetail() {
  const selectedNodeId = useStore((s) => s.selectedNodeId);

  const query = useQuery({
    queryKey: ['node', selectedNodeId],
    queryFn: () => getNodeDetail(selectedNodeId),
    enabled: !!selectedNodeId,
    staleTime: 5 * 60 * 1000,
  });

  if (!selectedNodeId) {
    return { nodeDetail: null, isLoading: false, error: null };
  }
  return {
    nodeDetail: query.data || null,
    isLoading: query.isLoading,
    error: query.error,
  };
}
