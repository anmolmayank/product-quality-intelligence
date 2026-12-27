import { apiClient } from '../../services/api/client'
import type {
  CapaActionCreate,
  CapaActionDetail,
  CapaActionPage,
  CapaStatus,
  CapaActionUpdate,
} from './types'

export async function getCapaActions(params: {
  status?: CapaStatus
  offset: number
  limit: number
}): Promise<CapaActionPage> {
  const response = await apiClient.get<CapaActionPage>('/capa', { params })
  return response.data
}

export async function getCapaAction(id: number): Promise<CapaActionDetail> {
  const response = await apiClient.get<CapaActionDetail>(`/capa/actions/${id}`)
  return response.data
}

export async function createCapaAction(
  analysisId: number,
  payload: CapaActionCreate,
): Promise<CapaActionDetail> {
  const response = await apiClient.post<CapaActionDetail>(
    `/capa/analyses/${analysisId}/actions`,
    payload,
  )
  return response.data
}

export async function updateCapaAction(
  id: number,
  payload: CapaActionUpdate,
): Promise<CapaActionDetail> {
  const response = await apiClient.patch<CapaActionDetail>(
    `/capa/actions/${id}`,
    payload,
  )
  return response.data
}
