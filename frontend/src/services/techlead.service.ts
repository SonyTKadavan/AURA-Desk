import api from './api'

// Matches DepartmentTicketResponse from backend
export interface DepartmentTicket {
  ticket_id: string
  title: string
  status: string | null
  ml_priority: string | null
  assigned_engineer_id: number | null
  assigned_engineer_user_id: number | null
  sla_response_due_at: string | null
  sla_resolution_due_at: string | null
  sla_response_breached: boolean | null
  sla_resolution_breached: boolean | null
  escalated: boolean | null
  created_at: string | null
  updated_at: string | null
}

export interface DepartmentTicketFilters {
  status?: string
  escalated?: boolean
  sla_response_breached?: boolean
  sla_resolution_breached?: boolean
  priority?: string
  breach_or_escalated?: boolean
}

export interface OverrideRequest {
  new_engineer_id: number
  reason: string
}

export const techLeadService = {
  /**
   * Fetch department tickets with optional filters.
   * GET /api/v1/techlead/tickets
   */
  async getDepartmentTickets(filters: DepartmentTicketFilters = {}): Promise<DepartmentTicket[]> {
    const params: Record<string, string> = {}
    if (filters.status !== undefined) params.status = filters.status
    if (filters.escalated !== undefined) params.escalated = String(filters.escalated)
    if (filters.sla_response_breached !== undefined) params.sla_response_breached = String(filters.sla_response_breached)
    if (filters.sla_resolution_breached !== undefined) params.sla_resolution_breached = String(filters.sla_resolution_breached)
    if (filters.priority !== undefined) params.priority = filters.priority
    if (filters.breach_or_escalated !== undefined) params.breach_or_escalated = String(filters.breach_or_escalated)

    const response = await api.get<DepartmentTicket[]>('/techlead/tickets', { params })
    return response.data
  },

  /**
   * Get escalated OR SLA-breached tickets.
   * Uses server-side OR filter via breach_or_escalated=true — single request.
   */
  async getEscalatedOrBreachedTickets(): Promise<DepartmentTicket[]> {
    return techLeadService.getDepartmentTickets({ breach_or_escalated: true })
  },

  /**
   * Override ticket assignment.
   * POST /api/v1/assignments/{ticket_id}/manual is for unassigned,
   * for overrides we need a reassign endpoint.
   * Uses the assignment override endpoint.
   */
  async overrideAssignment(ticketId: string, request: OverrideRequest): Promise<{ message: string }> {
    const response = await api.post<{ message: string }>(
      `/assignments/${ticketId}/override`,
      request
    )
    return response.data
  },
}
