import { useQuery } from '@tanstack/react-query'
import {
  getAnalyticsCapa,
  getAnalyticsPareto,
  getAnalyticsSeverity,
  getAnalyticsSummary,
  getAnalyticsTrends,
  getIngestionBatches,
} from './api'
import type {
  AnalyticsParetoParams,
  AnalyticsTrendsParams,
  IngestionBatchParams,
} from './api'

export const dashboardQueryKeys = {
  analyticsSummary: ['analytics', 'summary'] as const,
  analyticsTrends: (params: AnalyticsTrendsParams) =>
    ['analytics', 'trends', params] as const,
  analyticsPareto: (params: AnalyticsParetoParams) =>
    ['analytics', 'pareto', params] as const,
  analyticsSeverity: ['analytics', 'severity'] as const,
  analyticsCapa: ['analytics', 'capa'] as const,
  ingestionBatches: (params: IngestionBatchParams) =>
    ['ingestion', 'batches', params] as const,
}

export function useAnalyticsSummaryQuery() {
  return useQuery({
    queryKey: dashboardQueryKeys.analyticsSummary,
    queryFn: getAnalyticsSummary,
  })
}

export function useAnalyticsTrendsQuery(params: AnalyticsTrendsParams) {
  return useQuery({
    queryKey: dashboardQueryKeys.analyticsTrends(params),
    queryFn: () => getAnalyticsTrends(params),
  })
}

export function useAnalyticsParetoQuery(params: AnalyticsParetoParams) {
  return useQuery({
    queryKey: dashboardQueryKeys.analyticsPareto(params),
    queryFn: () => getAnalyticsPareto(params),
  })
}

export function useAnalyticsSeverityQuery() {
  return useQuery({
    queryKey: dashboardQueryKeys.analyticsSeverity,
    queryFn: getAnalyticsSeverity,
  })
}

export function useAnalyticsCapaQuery() {
  return useQuery({
    queryKey: dashboardQueryKeys.analyticsCapa,
    queryFn: getAnalyticsCapa,
  })
}

export function useIngestionBatchesQuery(params: IngestionBatchParams) {
  return useQuery({
    queryKey: dashboardQueryKeys.ingestionBatches(params),
    queryFn: () => getIngestionBatches(params),
  })
}
