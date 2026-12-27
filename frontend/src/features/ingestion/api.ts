import { apiClient } from '../../services/api/client'
import { getIngestionBatches } from '../dashboard/api'
import type { IngestionBatchPage } from '../dashboard/types'
import type { BatchUploadResponse, UploadBatchFile } from './types'

export { getIngestionBatches }

export async function uploadIngestionBatch(
  files: UploadBatchFile[],
): Promise<BatchUploadResponse> {
  const formData = new FormData()
  for (const { file, source_type } of files) {
    formData.append('files', file, file.name)
    formData.append('source_type', source_type)
  }

  const response = await apiClient.post<BatchUploadResponse>(
    '/ingestion/batches',
    formData,
  )
  return response.data
}

export async function getIngestionBatch(
  batchReference: string,
): Promise<BatchUploadResponse> {
  const response = await apiClient.get<BatchUploadResponse>(
    `/ingestion/batches/${encodeURIComponent(batchReference)}`,
  )
  return response.data
}

export async function retryIngestionFile(
  sourceFileId: number,
): Promise<BatchUploadResponse> {
  const response = await apiClient.post<BatchUploadResponse>(
    `/ingestion/files/${sourceFileId}/retry`,
  )
  return response.data
}

export type { IngestionBatchPage }
