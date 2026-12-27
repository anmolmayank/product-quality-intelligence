export type RootCauseStatus =
  | 'running'
  | 'insufficient_evidence'
  | 'pending_review'
  | 'approved'
  | 'rejected'
  | 'failed'

export interface FiveWhyStep {
  path_number: number
  why_number: number
  question: string
  answer: string
  conclusion_type: 'fact' | 'inference' | 'hypothesis'
  evidence_record_ids: number[]
}

export interface RootCauseAnalysis {
  id: number
  cluster_id: number | null
  source_record_id: number | null
  problem_statement: string
  status: RootCauseStatus
  review_status: 'pending' | 'approved' | 'rejected'
  evidence_record_ids: number[]
  analysis_data: RootCauseAnalysisData
  model_name: string
  prompt_version: string
  generated_at: string
  approved_at: string | null
  steps: FiveWhyStep[]
}

export interface RootCauseGeneratedStep {
  why_number: number
  answer: string
  conclusion_type: 'fact' | 'inference' | 'hypothesis'
  evidence_record_ids: number[]
}

export interface RootCauseCausalPath {
  path_number: number
  steps: RootCauseGeneratedStep[]
}

export interface RootCauseAnalysisData {
  evidence_sufficient?: boolean
  root_cause_assessment?: string
  missing_evidence?: string[]
  paths?: RootCauseCausalPath[]
  error?: string
  [field: string]: unknown
}

export interface RootCauseAnalysisPage {
  total: number
  offset: number
  limit: number
  items: RootCauseAnalysis[]
}

export interface RootCauseRequest {
  problem_statement: string
  cluster_id?: number
  source_record_id?: number
}

export interface RootCauseReviewRequest {
  decision: 'approved' | 'rejected'
  reviewer: string
  note?: string
}
