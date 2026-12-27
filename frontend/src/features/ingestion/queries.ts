import {
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'
import {
  getIngestionBatch,
  getIngestionBatches,
  retryIngestionFile,
  uploadIngestionBatch,
} from './api'
import type { UploadBatchFile } from './types'

export interface BatchHistoryParams {
  offset: number
  limit: number
}

export const ingestionQueryKeys = {
  batches: ['ingestion', 'batches'] as const,
  batchList: (params: BatchHistoryParams) =>
    ['ingestion', 'batches', params] as const,
  batchDetail: (batchReference: string) =>
    ['ingestion', 'batch', batchReference] as const,
}

export function useBatchHistoryQuery(params: BatchHistoryParams) {
  return useQuery({
    queryKey: ingestionQueryKeys.batchList(params),
    queryFn: () => getIngestionBatches(params),
  })
}

export function useBatchDetailQuery(batchReference: string | null) {
  return useQuery({
    queryKey: ingestionQueryKeys.batchDetail(batchReference ?? ''),
    queryFn: () => getIngestionBatch(batchReference ?? ''),
    enabled: batchReference !== null,
  })
}

export function useUploadIngestionBatchMutation() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (files: UploadBatchFile[]) => uploadIngestionBatch(files),
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ingestionQueryKeys.batches,
      })
    },
  })
}

export function useRetryIngestionFileMutation() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (sourceFileId: number) => retryIngestionFile(sourceFileId),
    onSuccess: async (response) => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ingestionQueryKeys.batches,
        }),
        queryClient.invalidateQueries({
          queryKey: ingestionQueryKeys.batchDetail(response.batch_reference),
        }),
      ])
    },
  })
}
