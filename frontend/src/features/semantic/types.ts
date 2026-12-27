export interface SimilarRecord {
  source_record_id: number
  external_record_id: string | null
  record_type: string
  description: string
  similarity_score: number
}

export interface SimilaritySearchResponse {
  query_record_id: number
  model_name: string
  retrieval_method: string
  elapsed_ms: number
  results: SimilarRecord[]
}

export interface ClusterMembershipResponse {
  source_record_id: number
  cluster_confidence: number
}

export interface ClusterResponse {
  id: number
  label: string
  summary: string
  member_count: number
  algorithm: string
  status: string
  members: ClusterMembershipResponse[]
}

export interface EmbeddingGenerationResponse {
  model_name: string
  requested_records: number
  embedded_records: number
  elapsed_ms: number
}

export interface ClusteringResponse {
  clusters_created: number
  clustered_records: number
  unclustered_records: number
  epsilon: number
  min_samples: number
  elapsed_ms: number
  clusters: ClusterResponse[]
}
