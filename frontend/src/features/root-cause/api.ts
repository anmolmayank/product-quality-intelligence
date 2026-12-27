import { apiClient } from '../../services/api/client'
import type {
  RootCauseAnalysis,
  RootCauseAnalysisPage,
  RootCauseRequest,
  RootCauseReviewRequest,
  RootCauseStatus,
} from './types'

export async function getRootCauseAnalyses(params: {
  status?: RootCauseStatus
  offset: number
  limit: number
}): Promise<RootCauseAnalysisPage> {
  const response = await apiClient.get<RootCauseAnalysisPage>(
    '/root-cause/analyses',
    { params },
  )
  return response.data
}

export async function getRootCauseAnalysis(
  id: number,
): Promise<RootCauseAnalysis> {
  const response = await apiClient.get<RootCauseAnalysis>(
    `/root-cause/analyses/${id}`,
  )
  return response.data
}

export async function analyzeRootCause(
  payload: RootCauseRequest,
): Promise<RootCauseAnalysis> {
  const response = await apiClient.post<RootCauseAnalysis>(
    '/root-cause/analyze',
    payload,
  )
  return response.data
}

export async function reviewRootCauseAnalysis(
  id: number,
  payload: RootCauseReviewRequest,
): Promise<RootCauseAnalysis> {
  const response = await apiClient.post<RootCauseAnalysis>(
    `/root-cause/analyses/${id}/review`,
    payload,
  )
  return response.data
}
