import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  assessClusterRisk,
  assessRecordRisk,
  getRiskAssessment,
  getRiskAssessments,
} from './api'
import type { RiskAssessment } from './types'
import type { RiskAssessmentParams } from './types'

export const riskQueryKeys = {
  list: (params: RiskAssessmentParams) => ['risks', params] as const,
  detail: (id: number) => ['risks', id] as const,
}

export function useRiskAssessmentsQuery(params: RiskAssessmentParams) {
  return useQuery({
    queryKey: riskQueryKeys.list(params),
    queryFn: () => getRiskAssessments(params),
  })
}

export function useRiskAssessmentQuery(id: number | null) {
  return useQuery({
    queryKey: riskQueryKeys.detail(id ?? 0),
    queryFn: () => getRiskAssessment(id ?? 0),
    enabled: id !== null,
  })
}

function useAssessRiskMutation(
  mutationFn: (id: number) => Promise<RiskAssessment>,
) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['risks'] })
    },
  })
}

export function useAssessRecordRiskMutation() {
  return useAssessRiskMutation(assessRecordRisk)
}

export function useAssessClusterRiskMutation() {
  return useAssessRiskMutation(assessClusterRisk)
}
