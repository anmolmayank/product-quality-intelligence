import { apiClient } from '../../services/api/client'
import type {
  ClusterResponse,
  ClusteringResponse,
  EmbeddingGenerationResponse,
  SimilaritySearchResponse,
} from './types'

export async function searchSimilarRecords(
  sourceRecordId: number,
  topK: number,
): Promise<SimilaritySearchResponse> {
  const response = await apiClient.get<SimilaritySearchResponse>(
    `/semantic/similar/${sourceRecordId}`,
    { params: { top_k: topK } },
  )
  return response.data
}

export async function generateEmbeddings(): Promise<EmbeddingGenerationResponse> {
  const response = await apiClient.post<EmbeddingGenerationResponse>(
    '/semantic/embeddings',
    {},
  )
  return response.data
}

export async function getClusters(includeArchived = false): Promise<ClusterResponse[]> {
  const response = await apiClient.get<ClusterResponse[]>('/clusters', {
    params: { include_archived: includeArchived },
  })
  return response.data
}

export async function rebuildClusters(): Promise<ClusteringResponse> {
  const response = await apiClient.post<ClusteringResponse>('/clusters/rebuild')
  return response.data
}

export async function getCluster(clusterId: number): Promise<ClusterResponse> {
  const response = await apiClient.get<ClusterResponse>(`/clusters/${clusterId}`)
  return response.data
}
