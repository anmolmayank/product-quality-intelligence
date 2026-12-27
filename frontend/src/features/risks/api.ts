import { apiClient } from '../../services/api/client'
import type {
  RiskAssessment,
  RiskAssessmentPage,
  RiskAssessmentParams,
} from './types'

export async function getRiskAssessments(
  params: RiskAssessmentParams,
): Promise<RiskAssessmentPage> {
  const response = await apiClient.get<RiskAssessmentPage>('/risks', { params })
  return response.data
}

export async function getRiskAssessment(id: number): Promise<RiskAssessment> {
  const response = await apiClient.get<RiskAssessment>(`/risks/${id}`)
  return response.data
}

export async function assessRecordRisk(id: number): Promise<RiskAssessment> {
  const response = await apiClient.post<RiskAssessment>(
    `/risks/records/${id}/assess`,
  )
  return response.data
}

export async function assessClusterRisk(id: number): Promise<RiskAssessment> {
  const response = await apiClient.post<RiskAssessment>(
    `/risks/clusters/${id}/assess`,
  )
  return response.data
}
