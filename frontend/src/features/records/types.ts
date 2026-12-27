import type { SourceType } from '../dashboard/types'

export interface SourceRecordResponse {
  id: number
  source_file_id: number
  original_filename: string
  external_record_id: string | null
  source_data: Record<string, string>
  row_number: number
  record_type: string
  original_description: string
  normalized_description: string | null
  severity: string
  customer_impact: number
  business_impact: number
  content_fingerprint: string
  duplicate_of_id: number | null
  is_duplicate: boolean
  created_at: string
}

export interface SourceRecordPage {
  total: number
  offset: number
  limit: number
  items: SourceRecordResponse[]
}

export interface SourceRecordParams {
  source_type?: SourceType
  search?: string
  content_fingerprint?: string
  cluster_id?: number
  include_duplicates: boolean
  offset: number
  limit: number
}
