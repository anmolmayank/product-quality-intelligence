export type SourceType = 'defect_report' | 'warranty_claim' | 'support_ticket'

export type Severity =
  | 'unknown'
  | 'low'
  | 'medium'
  | 'high'
  | 'critical'
  | 'safety_critical'

export type FileStatus =
  | 'uploaded'
  | 'validating'
  | 'validated'
  | 'validation_failed'
  | 'processing'
  | 'completed'
  | 'failed'

export type BatchStatus =
  | 'pending'
  | 'processing'
  | 'completed'
  | 'partially_failed'
  | 'failed'

export interface AnalyticsSummaryResponse {
  total_records: number
  independent_records: number
  duplicate_submissions: number
  records_by_source_type: Record<string, number>
  active_clusters: number
  latest_risk_counts: Record<string, number>
  capa_status_counts: Record<string, number>
}

export interface TrendPoint {
  date: string
  count: number
}

export interface TrendResponse {
  source_type: string
  points: TrendPoint[]
}

export interface ParetoItem {
  fingerprint: string
  description: string
  frequency: number
  cumulative_percent: number
  source_record_ids: number[]
  cluster_ids: number[]
}

export interface ParetoResponse {
  total_independent_records: number
  items: ParetoItem[]
}

export interface SeverityDistributionResponse {
  total_independent_records: number
  counts: Record<Severity, number>
}

export interface CapaAnalyticsResponse {
  total_actions: number
  status_counts: Record<string, number>
  action_type_counts: Record<string, number>
  overdue_actions: number
}

export interface BatchFileSummary {
  source_file_id: number
  original_filename: string
  source_type: SourceType
  status: FileStatus
  total_records: number
  valid_records: number
  rejected_records: number
}

export interface IngestionBatchSummary {
  batch_reference: string
  status: BatchStatus
  created_at: string
  completed_at: string | null
  total_files: number
  successful_files: number
  failed_files: number
  files: BatchFileSummary[]
}

export interface IngestionBatchPage {
  total: number
  offset: number
  limit: number
  items: IngestionBatchSummary[]
}
