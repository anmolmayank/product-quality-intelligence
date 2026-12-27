import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  analyzeRootCause,
  getRootCauseAnalyses,
  getRootCauseAnalysis,
  reviewRootCauseAnalysis,
} from './api'
import type {
  RootCauseAnalysis,
  RootCauseRequest,
  RootCauseReviewRequest,
  RootCauseStatus,
} from './types'

export const rootCauseQueryKeys = {
  list: (status: RootCauseStatus | undefined, offset: number, limit: number) =>
    ['root-cause', { status, offset, limit }] as const,
  detail: (id: number) => ['root-cause', id] as const,
}

export function useRootCauseAnalysesQuery(
  status: RootCauseStatus | undefined,
  offset: number,
  limit: number,
) {
  return useQuery({
    queryKey: rootCauseQueryKeys.list(status, offset, limit),
    queryFn: () => getRootCauseAnalyses({ status, offset, limit }),
  })
}

export function useRootCauseAnalysisQuery(id: number | null) {
  return useQuery({
    queryKey: rootCauseQueryKeys.detail(id ?? 0),
    queryFn: () => getRootCauseAnalysis(id ?? 0),
    enabled: id !== null,
  })
}

function useRootCauseMutation<TVariables, TData>(
  mutationFn: (variables: TVariables) => Promise<TData>,
) {
  const client = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ['root-cause'] })
      await client.invalidateQueries({ queryKey: ['capa'] })
    },
  })
}

export function useAnalyzeRootCauseMutation() {
  return useRootCauseMutation<RootCauseRequest, RootCauseAnalysis>(
    analyzeRootCause,
  )
}

export function useReviewRootCauseMutation() {
  return useRootCauseMutation<
    { id: number; payload: RootCauseReviewRequest },
    RootCauseAnalysis
  >(({ id, payload }) => reviewRootCauseAnalysis(id, payload))
}
