import api from './api'
import { Ticket } from './ticket.service'

// ── Config ─────────────────────────────────────────────────────────────────────
export interface ConfigEntry {
  key: string
  value: string
  description?: string
  updated_at: string
}

// ── System Status ──────────────────────────────────────────────────────────────
export interface SystemStatus {
  database: string
  ml_models: boolean
  kb_index: boolean
  llm_available: boolean
  total_tickets: number
  pending_review: number
  escalated_count: number
  sla_response_breached_count: number
  sla_resolution_breached_count: number
}

// ── Review ─────────────────────────────────────────────────────────────────────
export interface AdminReviewRequest {
  approved_category?: string
  approved_priority?: string
}

export interface ReviewResult {
  message: string
  ticket_id: string
  category: string | null
  priority: string | null
}

// ── Engineer ───────────────────────────────────────────────────────────────────
export interface Engineer {
  id: number
  user_id: number
  email: string
  name: string
  role: 'ENGINEER' | 'TECH_LEAD'
  department_id: number
  department_name: string
  skills: string[]
  current_ticket_count: number
  max_tickets: number
  is_available: boolean
  created_at: string
}

export interface Department {
  id: number
  name: string
  description?: string
  engineer_count: number
}

export interface Skill {
  id: number
  name: string
  description?: string
}

export interface CreateEngineerRequest {
  email: string
  name: string
  password: string
  department_id: number
  skill_ids: number[]
  max_tickets?: number
}

export interface UpdateEngineerRequest {
  department_id?: number
  skill_ids?: number[]
  max_tickets?: number
}

// ── SLA ────────────────────────────────────────────────────────────────────────
export interface SLAPolicy {
  id: number
  priority: string
  response_time_minutes: number
  resolution_time_minutes: number
  updated_at: string
  updated_by: number | null
}

export interface UpdateSLAPolicyRequest {
  response_time_minutes: number
  resolution_time_minutes: number
}

// ── Mappings ───────────────────────────────────────────────────────────────────
export interface CategoryMapping {
  id: number
  category: string
  department_id: number
  department_name: string
  updated_at: string
}

export interface UpdateMappingRequest {
  department_id: number
}

// ── Audit ──────────────────────────────────────────────────────────────────────
export interface AuditLog {
  id: number
  timestamp: string
  actor_type: string
  actor_id: number | null
  action: string
  resource_type: string
  resource_id: string | null
  details: string | null
  reason: string | null
}

export interface AuditFilters {
  action?: string
  resource_type?: string
  hours?: number
  limit?: number
}

// ── KB Articles ────────────────────────────────────────────────────────────────
export interface KBArticle {
  id: number
  kb_id: string
  title: string
  problem: string
  resolution: string
  category?: string
  tags?: string
  source_ticket_id?: string
  status: string
  approved_by?: number
  approved_at?: string
  created_at: string
  updated_at: string
}

export interface ResolvedTicketForKB {
  ticket_id: string
  title: string
  description: string
  ml_category?: string
  resolution_summary?: string
  resolved_at?: string
  already_in_kb: boolean
}

export interface CreateKBArticleRequest {
  source_ticket_id: string
  title: string
  problem: string
  resolution: string
  category?: string
  tags?: string
}

export interface UpdateKBArticleRequest {
  title?: string
  problem?: string
  resolution?: string
  category?: string
  tags?: string
}

// ── Public Config ──────────────────────────────────────────────────────────────
export interface PublicConfig {
  ml_confidence_threshold: number
}

// ── Service ────────────────────────────────────────────────────────────────────
export const adminService = {

  // System Status
  async getSystemStatus(): Promise<SystemStatus> {
    const response = await api.get<SystemStatus>('/admin/status')
    return response.data
  },

  // Config
  async getConfig(): Promise<ConfigEntry[]> {
    const response = await api.get<ConfigEntry[]>('/admin/config')
    return response.data
  },

  async updateConfig(key: string, value: string): Promise<ConfigEntry> {
    const response = await api.put<ConfigEntry>('/admin/config', { key, value })
    return response.data
  },

  // ML Review
  async getPendingReviewTickets(): Promise<Ticket[]> {
    const response = await api.get<Ticket[]>('/admin/tickets/pending-review')
    return response.data
  },

  async reviewTicket(ticketId: string, review: AdminReviewRequest): Promise<ReviewResult> {
    const response = await api.post<ReviewResult>(`/admin/tickets/${ticketId}/review`, review)
    return response.data
  },

  // ML / KB info (for future system status page)
  async getMLInfo(): Promise<any> {
    const response = await api.get('/admin/ml/info')
    return response.data
  },

  async getKBStats(): Promise<any> {
    const response = await api.get('/admin/kb/stats')
    return response.data
  },

  // SLA Policies
  async getSLAPolicies(): Promise<SLAPolicy[]> {
    const response = await api.get<SLAPolicy[]>('/admin/sla')
    return response.data
  },

  async updateSLAPolicy(priority: string, data: UpdateSLAPolicyRequest): Promise<SLAPolicy> {
    const response = await api.put<SLAPolicy>(`/admin/sla/${priority}`, data)
    return response.data
  },

  // Category → Department Mappings
  async getCategoryMappings(): Promise<CategoryMapping[]> {
    const response = await api.get<CategoryMapping[]>('/admin/mappings')
    return response.data
  },

  async updateCategoryMapping(category: string, data: UpdateMappingRequest): Promise<CategoryMapping> {
    const response = await api.put<CategoryMapping>(`/admin/mappings/${encodeURIComponent(category)}`, data)
    return response.data
  },

  // Audit Logs
  async getAuditLogs(filters: AuditFilters = {}): Promise<AuditLog[]> {
    const response = await api.get<AuditLog[]>('/admin/audit-logs', { params: filters })
    return response.data
  },

  async getAuditSummary(): Promise<any> {
    const response = await api.get('/admin/audit-logs/summary')
    return response.data
  },

  // Engineers
  async getEngineers(): Promise<Engineer[]> {
    const response = await api.get<Engineer[]>('/users/engineers')
    return response.data
  },

  async createEngineer(data: CreateEngineerRequest): Promise<Engineer> {
    const response = await api.post<Engineer>('/users/engineers', data)
    return response.data
  },

  async updateEngineer(engineerId: number, data: UpdateEngineerRequest): Promise<Engineer> {
    const response = await api.patch<Engineer>(`/users/engineers/${engineerId}`, data)
    return response.data
  },

  async updateEngineerAvailability(engineerId: number, isAvailable: boolean): Promise<void> {
    await api.patch(`/users/engineers/${engineerId}/availability`, null, {
      params: { is_available: isAvailable },
    })
  },

  async promoteEngineer(engineerId: number, promote: boolean): Promise<any> {
    const response = await api.patch(`/users/engineers/${engineerId}/role`, null, {
      params: { promote },
    })
    return response.data
  },

  // Public config (no role restriction — safe for all authenticated views)
  async getPublicConfig(): Promise<PublicConfig> {
    const response = await api.get<PublicConfig>('/config/public')
    return response.data
  },

  // Departments & Skills
  async getDepartments(): Promise<Department[]> {
    const response = await api.get<Department[]>('/users/departments')
    return response.data
  },

  async getSkills(): Promise<Skill[]> {
    const response = await api.get<Skill[]>('/users/skills')
    return response.data
  },

  // KB Articles
  async getResolvedTicketsForKB(): Promise<ResolvedTicketForKB[]> {
    const response = await api.get<ResolvedTicketForKB[]>('/admin/kb/resolved-tickets')
    return response.data
  },

  async getKBArticles(statusFilter?: string): Promise<KBArticle[]> {
    const params = statusFilter ? { status_filter: statusFilter } : {}
    const response = await api.get<KBArticle[]>('/admin/kb/articles', { params })
    return response.data
  },

  async createKBArticle(data: CreateKBArticleRequest): Promise<KBArticle> {
    const response = await api.post<KBArticle>('/admin/kb/articles', data)
    return response.data
  },

  async approveKBArticle(articleId: number): Promise<KBArticle> {
    const response = await api.post<KBArticle>(`/admin/kb/articles/${articleId}/approve`)
    return response.data
  },

  async rejectKBArticle(articleId: number): Promise<KBArticle> {
    const response = await api.post<KBArticle>(`/admin/kb/articles/${articleId}/reject`)
    return response.data
  },

  async updateKBArticle(articleId: number, data: UpdateKBArticleRequest): Promise<KBArticle> {
    const response = await api.put<KBArticle>(`/admin/kb/articles/${articleId}`, data)
    return response.data
  },

  async deleteKBArticle(articleId: number): Promise<void> {
    await api.delete(`/admin/kb/articles/${articleId}`)
  },
}
