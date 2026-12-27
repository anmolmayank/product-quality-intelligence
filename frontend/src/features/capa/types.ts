export type CapaActionType = 'corrective' | 'preventive'
export type CapaPriority = 'low' | 'medium' | 'high' | 'critical'
export type CapaStatus =
  | 'planned'
  | 'open'
  | 'in_progress'
  | 'implemented'
  | 'verified'
  | 'ineffective'
  | 'cancelled'

export interface CapaAction {
  id: number
  analysis_id: number
  action_type: CapaActionType
  title: string
  description: string
  owner: string
  priority: CapaPriority
  due_date: string
  success_criteria: string
  status: CapaStatus
  verification_evidence: string | null
  created_at: string
  updated_at: string
}

export interface CapaActionHistory {
  id: number
  previous_status: string | null
  new_status: string
  changed_by: string
  note: string | null
  verification_evidence: string | null
  created_at: string
}

export interface CapaActionDetail extends CapaAction {
  history: CapaActionHistory[]
}

export interface CapaActionPage {
  total: number
  offset: number
  limit: number
  items: CapaAction[]
}

export interface CapaActionCreate {
  action_type: CapaActionType
  title: string
  description: string
  owner: string
  priority: CapaPriority
  due_date: string
  success_criteria: string
}

export interface CapaActionUpdate {
  status: CapaStatus
  changed_by: string
  note?: string
  verification_evidence?: string
}
