import type {
  AnalyticsSummaryResponse,
  CapaAnalyticsResponse,
  IngestionBatchPage,
  ParetoResponse,
  SeverityDistributionResponse,
  SourceType,
  TrendResponse,
} from './types'
import { apiClient } from '../../services/api/client'

export interface AnalyticsTrendsParams {
  days: number
  source_type?: SourceType
}

export interface AnalyticsParetoParams {
  limit: number
}

export interface IngestionBatchParams {
  offset: number
  limit: number
}

export async function getAnalyticsSummary(): Promise<AnalyticsSummaryResponse> {
  const response =
    await apiClient.get<AnalyticsSummaryResponse>('/analytics/summary')
  return response.data
}

export async function getAnalyticsTrends(
  params: AnalyticsTrendsParams,
): Promise<TrendResponse[]> {
  const response = await apiClient.get<TrendResponse[]>('/analytics/trends', {
    params,
  })
  return response.data
}

export async function getAnalyticsPareto(
  params: AnalyticsParetoParams,
): Promise<ParetoResponse> {
  const response = await apiClient.get<ParetoResponse>('/analytics/pareto', {
    params,
  })
  return response.data
}

export async function getAnalyticsSeverity(): Promise<SeverityDistributionResponse> {
  const response = await apiClient.get<SeverityDistributionResponse>(
    '/analytics/severity',
  )
  return response.data
}

export async function getAnalyticsCapa(): Promise<CapaAnalyticsResponse> {
  const response =
    await apiClient.get<CapaAnalyticsResponse>('/analytics/capa')
  return response.data
}

export async function getIngestionBatches(
  params: IngestionBatchParams,
): Promise<IngestionBatchPage> {
  const response = await apiClient.get<IngestionBatchPage>(
    '/ingestion/batches',
    { params },
  )
  return response.data
}
