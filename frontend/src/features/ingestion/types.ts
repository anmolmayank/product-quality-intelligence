import type { BatchStatus, FileStatus, SourceType } from '../dashboard/types'

export type { BatchStatus, FileStatus, SourceType } from '../dashboard/types'

export interface RowRejection {
  row_number: number
  reason: string
}

export interface IndividualFileResult {
  source_file_id: number
  original_filename: string
  source_type: SourceType
  status: FileStatus
  total_records: number
  valid_records: number
  rejected_records: number
  errors: string[]
  rejected_rows: RowRejection[]
}

export interface BatchUploadResponse {
  batch_reference: string
  status: BatchStatus
  total_files: number
  successful_files: number
  failed_files: number
  files: IndividualFileResult[]
}

export interface UploadBatchFile {
  file: File
  source_type: SourceType
}
