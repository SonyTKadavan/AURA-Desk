import api from './api'

export interface Ticket {
  id: number
  ticket_id: string
  title: string
  description: string
  status: 'OPEN' | 'IN_PROGRESS' | 'WAITING' | 'RESOLVED' | 'CLOSED'
  ml_category?: string
  ml_priority?: string
  ml_final_confidence?: number
  is_ml_classified: boolean
  requires_admin_review: boolean
  assigned_engineer_id?: number
  assigned_engineer_name?: string
  resolution_summary?: string
  created_at: string
  updated_at: string
  sla_response_due_at?: string
  sla_resolution_due_at?: string
  sla_response_breached?: boolean
  sla_resolution_breached?: boolean
}

export interface CreateTicketRequest {
  title: string
  description: string
  attachment_path?: string
}

export interface KBArticle {
  kb_id: string
  title: string
  problem: string
  resolution: string
  metadata: {
    category?: string
    [key: string]: any
  }
  similarity_score: number
}

export interface KBSuggestionsResponse {
  kb_articles: KBArticle[]
  summary?: string
  llm_success: boolean
  llm_error?: string
}

export interface ClassificationResult {
  ticket_id: string
  classification: {
    category: string
    confidence: number
    is_clear: boolean
  }
  assignment?: {
    engineer_id: number
    engineer_name: string
    assignment_type: string
  }
  requires_admin_review: boolean
}

export interface TicketComment {
  id: number
  ticket_id: string
  user_id: number
  user_name: string
  user_role: string
  content: string
  attachment_filename?: string
  attachment_path?: string
  is_internal: boolean
  created_at: string
}

export const ticketService = {
  async createTicket(ticket: CreateTicketRequest): Promise<Ticket> {
    const response = await api.post<Ticket>('/tickets', ticket)
    return response.data
  },
  
  async getTickets(): Promise<Ticket[]> {
    const response = await api.get<Ticket[]>('/tickets')
    return response.data
  },
  
  async getTicket(ticketId: string): Promise<Ticket> {
    const response = await api.get<Ticket>(`/tickets/${ticketId}`)
    return response.data
  },
  
  async getKBSuggestions(ticketId: string): Promise<KBSuggestionsResponse> {
    const response = await api.post<KBSuggestionsResponse>(`/tickets/${ticketId}/kb-suggestions`)
    return response.data
  },
  
  async selfResolve(ticketId: string): Promise<{ message: string; ticket_id: string }> {
    const response = await api.post(`/tickets/${ticketId}/self-resolve`)
    return response.data
  },
  
  async classifyAndAssign(ticketId: string): Promise<ClassificationResult> {
    const response = await api.post<ClassificationResult>(`/tickets/${ticketId}/classify-and-assign`)
    return response.data
  },
  
  async updateTicketStatus(ticketId: string, status: string, resolution_summary?: string): Promise<Ticket> {
    const response = await api.patch<Ticket>(`/tickets/${ticketId}/status`, { status, resolution_summary })
    return response.data
  },

  // --- Comments ---

  async getComments(ticketId: string): Promise<TicketComment[]> {
    const response = await api.get<TicketComment[]>(`/tickets/${ticketId}/comments`)
    return response.data
  },

  async addComment(ticketId: string, content: string, isInternal: boolean = false): Promise<TicketComment> {
    const response = await api.post<TicketComment>(`/tickets/${ticketId}/comments`, {
      content,
      is_internal: isInternal,
    })
    return response.data
  },

  async addCommentWithAttachment(ticketId: string, content: string, file: File, isInternal: boolean = false): Promise<TicketComment> {
    const formData = new FormData()
    formData.append('content', content)
    formData.append('is_internal', String(isInternal))
    formData.append('file', file)
    const response = await api.post<TicketComment>(`/tickets/${ticketId}/comments/with-attachment`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  async uploadAttachment(ticketId: string, file: File): Promise<{ filename: string; saved_as: string; message: string }> {
    const formData = new FormData()
    formData.append('file', file)
    const response = await api.post(`/tickets/${ticketId}/attachments`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  getAttachmentUrl(filename: string): string {
    return `/api/v1/tickets/attachments/${filename}`
  },

  async downloadAttachment(filename: string, originalName?: string): Promise<void> {
    const response = await api.get(`/tickets/attachments/${filename}`, {
      responseType: 'blob',
    })
    const blob = new Blob([response.data])
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = originalName || filename
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    window.URL.revokeObjectURL(url)
  },
}
