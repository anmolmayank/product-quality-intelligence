import { useQuery } from '@tanstack/react-query'
import { getSourceRecord, getSourceRecords } from './api'
import type { SourceRecordParams } from './types'

export const recordQueryKeys = {
  list: (params: SourceRecordParams) => ['records', 'list', params] as const,
  detail: (sourceRecordId: number) =>
    ['records', 'detail', sourceRecordId] as const,
}

export function useSourceRecordsQuery(params: SourceRecordParams) {
  return useQuery({
    queryKey: recordQueryKeys.list(params),
    queryFn: () => getSourceRecords(params),
  })
}

export function useSourceRecordQuery(sourceRecordId: number | null) {
  return useQuery({
    queryKey: recordQueryKeys.detail(sourceRecordId ?? 0),
    queryFn: () => getSourceRecord(sourceRecordId ?? 0),
    enabled: sourceRecordId !== null,
  })
}
