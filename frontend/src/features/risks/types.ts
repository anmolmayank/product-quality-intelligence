export type RiskCategory = 'low' | 'medium' | 'high' | 'critical'

export interface RiskAssessment {
  id: number
  cluster_id: number | null
  source_record_id: number | null
  risk_score: number
  risk_category: RiskCategory
  frequency: number
  severity_score: number
  customer_impact_score: number
  business_impact_score: number
  safety_escalation: boolean
  rule_version: string
  explanation: string
  created_at: string
}

export interface RiskAssessmentPage {
  total: number
  items: RiskAssessment[]
}

export interface RiskAssessmentParams {
  category?: RiskCategory
  offset: number
  limit: number
}
