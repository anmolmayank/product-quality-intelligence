import { apiClient } from '../../services/api/client'
import type { SourceRecordPage, SourceRecordParams, SourceRecordResponse } from './types'

export async function getSourceRecords(
  params: SourceRecordParams,
): Promise<SourceRecordPage> {
  const response = await apiClient.get<SourceRecordPage>('/records', {
    params,
  })
  return response.data
}

export async function getSourceRecord(
  sourceRecordId: number,
): Promise<SourceRecordResponse> {
  const response = await apiClient.get<SourceRecordResponse>(
    `/records/${sourceRecordId}`,
  )
  return response.data
}
