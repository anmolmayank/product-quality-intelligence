import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  generateEmbeddings,
  getCluster,
  getClusters,
  rebuildClusters,
  searchSimilarRecords,
} from './api'

export const semanticQueryKeys = {
  clusters: (includeArchived: boolean) =>
    ['clusters', { includeArchived }] as const,
  cluster: (clusterId: number) => ['clusters', clusterId] as const,
  similar: (recordId: number, topK: number) =>
    ['semantic', 'similar', { recordId, topK }] as const,
}

export function useSimilarRecordsQuery(recordId: number | null, topK: number) {
  return useQuery({
    queryKey: semanticQueryKeys.similar(recordId ?? 0, topK),
    queryFn: () => searchSimilarRecords(recordId ?? 0, topK),
    enabled: recordId !== null,
  })
}

export function useClustersQuery(includeArchived: boolean) {
  return useQuery({
    queryKey: semanticQueryKeys.clusters(includeArchived),
    queryFn: () => getClusters(includeArchived),
  })
}

export function useClusterQuery(clusterId: number | null) {
  return useQuery({
    queryKey: semanticQueryKeys.cluster(clusterId ?? 0),
    queryFn: () => getCluster(clusterId ?? 0),
    enabled: clusterId !== null,
  })
}

export function useGenerateEmbeddingsMutation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: generateEmbeddings,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['semantic'] })
    },
  })
}

export function useRebuildClustersMutation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: rebuildClusters,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['clusters'] }),
        queryClient.invalidateQueries({ queryKey: ['analytics'] }),
      ])
    },
  })
}
