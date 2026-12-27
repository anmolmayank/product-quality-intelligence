import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createCapaAction,
  getCapaAction,
  getCapaActions,
  updateCapaAction,
} from './api'
import type {
  CapaActionCreate,
  CapaActionDetail,
  CapaActionUpdate,
  CapaStatus,
} from './types'

export const capaQueryKeys = {
  list: (status: CapaStatus | undefined, offset: number, limit: number) =>
    ['capa', { status, offset, limit }] as const,
  detail: (id: number) => ['capa', id] as const,
}

export function useCapaActionsQuery(
  status: CapaStatus | undefined,
  offset: number,
  limit: number,
) {
  return useQuery({
    queryKey: capaQueryKeys.list(status, offset, limit),
    queryFn: () => getCapaActions({ status, offset, limit }),
  })
}

export function useCapaActionQuery(id: number | null) {
  return useQuery({
    queryKey: capaQueryKeys.detail(id ?? 0),
    queryFn: () => getCapaAction(id ?? 0),
    enabled: id !== null,
  })
}

function useCapaMutation<TVariables, TData>(
  mutationFn: (variables: TVariables) => Promise<TData>,
) {
  const client = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey: ['capa'] }),
        client.invalidateQueries({ queryKey: ['analytics'] }),
      ])
    },
  })
}

export function useCreateCapaActionMutation() {
  return useCapaMutation<
    { analysisId: number; payload: CapaActionCreate },
    CapaActionDetail
  >(({ analysisId, payload }) => createCapaAction(analysisId, payload))
}

export function useUpdateCapaActionMutation() {
  return useCapaMutation<
    { id: number; payload: CapaActionUpdate },
    CapaActionDetail
  >(({ id, payload }) => updateCapaAction(id, payload))
}
