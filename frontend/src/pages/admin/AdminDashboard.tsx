import { useState, useEffect } from 'react'
import Layout from '../../components/Layout'
import AdminNav from '../../components/AdminNav'
import { Ticket, ticketService } from '../../services/ticket.service'
import { adminService, SystemStatus } from '../../services/admin.service'

// Valid ML priority values — must match backend TicketPriority enum
const VALID_PRIORITIES = ['Low', 'Medium', 'Critical'] as const
type ValidPriority = typeof VALID_PRIORITIES[number]

// ── Review modal state ─────────────────────────────────────────────────────────
interface ReviewModalState {
  ticket: Ticket
  approvedCategory: string
  approvedPriority: string
  submitting: boolean
  error: string
}

export default function AdminDashboard() {
  // ── Data state ─────────────────────────────────────────────────────────────
  const [pendingTickets, setPendingTickets] = useState<Ticket[]>([])
  const [allTickets, setAllTickets] = useState<Ticket[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // ── Threshold (DB-driven) ──────────────────────────────────────────────────
  // Default matches backend seed; gets replaced on first load
  const [confidenceThreshold, setConfidenceThreshold] = useState<number>(0)
  const [thresholdLoaded, setThresholdLoaded] = useState(false)

  // ── UI state ───────────────────────────────────────────────────────────────
  const [filter, setFilter] = useState<'all' | 'review' | 'assigned'>('all')
  const [expandedTicket, setExpandedTicket] = useState<string | null>(null)
  const [reviewModal, setReviewModal] = useState<ReviewModalState | null>(null)

  useEffect(() => {
    loadData()
  }, [])

  // ── Data loading ───────────────────────────────────────────────────────────
  const loadData = async () => {
    setLoading(true)
    setError('')
    try {
      // Fetch all admin data in parallel: all tickets, pending-review tickets + live config
      const [allTix, pendingTix, config] = await Promise.all([
        ticketService.getTickets(),
        adminService.getPendingReviewTickets(),
        adminService.getConfig(),
      ])

      // Extract live confidence threshold from DB config
      const cfgEntry = config.find(c => c.key === 'ml_confidence_threshold')
      if (cfgEntry) {
        const parsed = parseFloat(cfgEntry.value)
        if (!isNaN(parsed)) {
          setConfidenceThreshold(parsed)
        }
      }
      setThresholdLoaded(true)

      setAllTickets(allTix)
      setPendingTickets(pendingTix)

      // Also load system status (non-blocking — used for total count stat + SLA stats)
      adminService.getSystemStatus().then(status => {
        setTotalFromStatus(status.total_tickets, status.pending_review)
        setSystemStatus(status)
      }).catch(() => {/* non-critical */})
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load admin data')
    } finally {
      setLoading(false)
    }
  }

  // ── Status stat override (async, non-blocking) ─────────────────────────────
  const [statusTotal, setStatusTotal] = useState<number | null>(null)
  const [statusPending, setStatusPending] = useState<number | null>(null)
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null)
  const setTotalFromStatus = (total: number, pending: number) => {
    setStatusTotal(total)
    setStatusPending(pending)
  }

  // ── ML/KB info (loaded async, non-blocking) ────────────────────────────────
  const [mlInfo, setMlInfo] = useState<any>(null)
  const [kbStats, setKbStats] = useState<any>(null)

  useEffect(() => {
    adminService.getMLInfo().then(setMlInfo).catch(() => {})
    adminService.getKBStats().then(setKbStats).catch(() => {})
  }, [])

  // ── Valid categories (loaded from mappings) ────────────────────────────────
  const [validCategories, setValidCategories] = useState<string[]>([])

  useEffect(() => {
    adminService.getCategoryMappings().then(mappings => {
      setValidCategories(mappings.map(m => m.category).sort())
    }).catch(() => {})
  }, [])

  // ── Review modal helpers ───────────────────────────────────────────────────
  const openReviewModal = (ticket: Ticket) => {
    setReviewModal({
      ticket,
      approvedCategory: ticket.ml_category || '',
      approvedPriority: ticket.ml_priority || '',
      submitting: false,
      error: '',
    })
  }

  const closeReviewModal = () => setReviewModal(null)

  const submitReview = async () => {
    if (!reviewModal) return

    // Frontend validation — approved_priority MUST match backend TicketPriority enum
    // or be blank (keep ML result). Backend does TicketPriority(value) with no try/catch
    // → a bad string causes a 500. Validate here before the request goes out.
    const priority = reviewModal.approvedPriority
    if (priority && !VALID_PRIORITIES.includes(priority as ValidPriority)) {
      setReviewModal(prev =>
        prev
          ? { ...prev, error: `Invalid priority "${priority}". Must be one of: ${VALID_PRIORITIES.join(', ')}` }
          : null
      )
      return
    }

    // Trim category; if blank treat as "keep ML result" (send undefined)
    const category = reviewModal.approvedCategory.trim() || undefined

    setReviewModal(prev => prev ? { ...prev, submitting: true, error: '' } : null)
    try {
      await adminService.reviewTicket(reviewModal.ticket.ticket_id, {
        approved_category: category,
        approved_priority: priority || undefined,
      })
      closeReviewModal()
      // Refresh the full list so reviewed ticket disappears from pending tab
      await loadData()
    } catch (err: any) {
      setReviewModal(prev =>
        prev
          ? { ...prev, submitting: false, error: err.response?.data?.detail || 'Review failed' }
          : null
      )
    }
  }

  // ── Helpers ────────────────────────────────────────────────────────────────
  const getStatusBadge = (status: string) => {
    const badges: Record<string, string> = {
      OPEN: 'badge-open',
      IN_PROGRESS: 'badge-in-progress',
      WAITING: 'badge-waiting',
      RESOLVED: 'badge-resolved',
      CLOSED: 'badge-closed',
    }
    return badges[status] || 'badge-open'
  }

  const formatDate = (dateStr: string) =>
    new Date(dateStr).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })

  const thresholdPct = thresholdLoaded
    ? Math.round(confidenceThreshold * 100)
    : '…'

  // ── Stats ──────────────────────────────────────────────────────────────────
  const classifiedTickets = allTickets.filter(t => t.is_ml_classified)
  const stats = {
    // Use system-status total when available; fallback to allTickets length
    total: statusTotal ?? allTickets.length,
    classified: classifiedTickets.length,
    autoAssigned: classifiedTickets.filter(t => !t.requires_admin_review && t.assigned_engineer_id).length,
    pendingReview: statusPending ?? pendingTickets.length,
    clearRate:
      classifiedTickets.length > 0
        ? (
            (classifiedTickets.filter(t => !t.requires_admin_review).length /
              classifiedTickets.length) *
            100
          ).toFixed(1)
        : '0',
  }

  // ── Filtered view ──────────────────────────────────────────────────────────
  // "All" shows every ticket in the system, "Review" shows only pending-review,
  // "Assigned" shows all tickets that have an assigned engineer.
  const filteredTickets = (() => {
    if (filter === 'review') return pendingTickets
    if (filter === 'assigned') return allTickets.filter(t => !!t.assigned_engineer_id)
    return allTickets
  })()

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <Layout title="Admin Dashboard">
      <AdminNav />

      {/* Welcome Banner */}
      <div className="page-banner">
        <h3>Welcome to the AURA Desk Admin Panel</h3>
        <p>Monitor system health, review ML classifications, manage engineers, and configure your helpdesk from here.</p>
      </div>

      {/* Stats Row 1 — Ticket Overview */}
      <div className="section-header">
        <h3>📈 Ticket Overview</h3>
        <span className="section-desc">Real-time ticket classification and assignment metrics</span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: '0.75rem', marginBottom: '1.5rem' }}>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--gray-700)' }}>{stats.total}</div>
          <div className="stat-label">Total Tickets</div>
          <div className="stat-detail">All tickets in system</div>
        </div>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--primary)' }}>{stats.classified}</div>
          <div className="stat-label">ML Classified</div>
          <div className="stat-detail">Auto-categorized by AI</div>
        </div>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--success)' }}>{stats.autoAssigned}</div>
          <div className="stat-label">Auto-Assigned</div>
          <div className="stat-detail">High confidence routing</div>
        </div>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--warning)' }}>{stats.pendingReview}</div>
          <div className="stat-label">Pending Review</div>
          <div className="stat-detail">Need manual approval</div>
        </div>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--success)' }}>{stats.clearRate}%</div>
          <div className="stat-label">Auto-Route Rate</div>
          <div className="stat-detail">No human review needed</div>
        </div>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--primary)' }}>
            {thresholdLoaded ? `${thresholdPct}%` : '…'}
          </div>
          <div className="stat-label">ML Threshold</div>
          <div className="stat-detail">Min confidence to auto-assign</div>
        </div>
      </div>

      {/* Stats Row 2 — SLA & Escalation */}
      <div className="section-header">
        <h3>🚨 SLA & Escalation Status</h3>
        <span className="section-desc">Service level tracking across all departments</span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem', marginBottom: '1.5rem' }}>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--danger)' }}>
            {systemStatus?.escalated_count ?? '…'}
          </div>
          <div className="stat-label">Escalated Tickets</div>
          <div className="stat-detail">Tickets flagged by engineers for escalation</div>
        </div>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--warning)' }}>
            {systemStatus?.sla_response_breached_count ?? '…'}
          </div>
          <div className="stat-label">Response SLA Breached</div>
          <div className="stat-detail">First response time exceeded</div>
        </div>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--danger)' }}>
            {systemStatus?.sla_resolution_breached_count ?? '…'}
          </div>
          <div className="stat-label">Resolution SLA Breached</div>
          <div className="stat-detail">Ticket resolution time exceeded</div>
        </div>
      </div>

      {/* System Components — ML & KB */}
      <div className="section-header">
        <h3>🖥 System Components</h3>
        <span className="section-desc">Health status of AI & infrastructure services</span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem', marginBottom: '1.5rem' }}>
        <div className="stat-card text-center">
          <div style={{ fontSize: '1.15rem', fontWeight: '700', color: systemStatus?.ml_models ? 'var(--success)' : 'var(--danger)' }}>
            <span className={`status-dot ${systemStatus?.ml_models ? 'online' : 'offline'}`}></span>
            {systemStatus?.ml_models ? 'Loaded' : 'Offline'}
          </div>
          <div className="stat-label">ML Classification Models</div>
          {mlInfo && (
            <div className="stat-detail">
              {mlInfo.categories?.length ?? 0} categories · {mlInfo.priorities?.length ?? 0} priorities
            </div>
          )}
        </div>
        <div className="stat-card text-center">
          <div style={{ fontSize: '1.15rem', fontWeight: '700', color: systemStatus?.kb_index ? 'var(--success)' : 'var(--danger)' }}>
            <span className={`status-dot ${systemStatus?.kb_index ? 'online' : 'offline'}`}></span>
            {systemStatus?.kb_index ? 'Loaded' : 'Offline'}
          </div>
          <div className="stat-label">Knowledge Base Index</div>
          {kbStats && (
            <div className="stat-detail">
              {kbStats.total_documents ?? 0} documents · {kbStats.index_size ?? 0} vectors
            </div>
          )}
        </div>
        <div className="stat-card text-center">
          <div style={{ fontSize: '1.15rem', fontWeight: '700', color: systemStatus?.llm_available ? 'var(--success)' : 'var(--warning)' }}>
            <span className={`status-dot ${systemStatus?.llm_available ? 'online' : 'warning'}`}></span>
            {systemStatus?.llm_available ? 'Available' : 'Offline'}
          </div>
          <div className="stat-label">LLM (Ollama)</div>
          <div className="stat-detail">Used for KB article summarization</div>
        </div>
        <div className="stat-card text-center">
          <div style={{ fontSize: '1.15rem', fontWeight: '700', color: systemStatus?.database === 'connected' ? 'var(--success)' : 'var(--danger)' }}>
            <span className={`status-dot ${systemStatus?.database === 'connected' ? 'online' : 'offline'}`}></span>
            {systemStatus?.database === 'connected' ? 'Connected' : 'Disconnected'}
          </div>
          <div className="stat-label">Database</div>
          <div className="stat-detail">SQLite persistence layer</div>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {/* How It Works */}
      <div className="info-tip">
        <span className="tip-icon">💡</span>
        <div>
          <strong>How ML classification works:</strong> When a user submits a ticket, the AI classifies it by category and priority.
          If the confidence is ≥{thresholdPct}%, the ticket is auto-assigned to the best-fit engineer. Otherwise, it appears in
          <strong> Pending Review</strong> for you to approve or correct before routing.
        </div>
      </div>

      {/* Filter Buttons */}
      <div className="filter-bar">
        <button
          className={`filter-btn ${filter === 'all' ? 'active' : ''}`}
          onClick={() => setFilter('all')}
        >
          All Tickets ({allTickets.length})
        </button>
        <button
          className={`filter-btn ${filter === 'review' ? 'active' : ''}`}
          onClick={() => setFilter('review')}
        >
          ⚠ Pending Review ({pendingTickets.length})
        </button>
        <button
          className={`filter-btn ${filter === 'assigned' ? 'active' : ''}`}
          onClick={() => setFilter('assigned')}
        >
          ✓ Assigned ({allTickets.filter(t => !!t.assigned_engineer_id).length})
        </button>
      </div>

      {/* Tickets Table */}
      <div className="card">
        <div className="card-header">📋 Tickets — ML Classification & Assignment View</div>

        {loading ? (
          <div className="loading">Loading tickets…</div>
        ) : filteredTickets.length === 0 ? (
          <p style={{ color: 'var(--gray-500)', textAlign: 'center', padding: '2rem' }}>
            No tickets found.
          </p>
        ) : (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Ticket ID</th>
                  <th>Title</th>
                  <th>Status</th>
                  <th>Priority</th>
                  <th>ML Category (→Dept)</th>
                  <th>Confidence</th>
                  <th>Assignment</th>
                  <th>Assigned Engineer</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredTickets.map(ticket => (
                  <>
                    <tr
                      key={ticket.id}
                      style={{ cursor: 'pointer' }}
                      onClick={() =>
                        setExpandedTicket(expandedTicket === ticket.ticket_id ? null : ticket.ticket_id)
                      }
                    >
                      <td><code style={{ fontSize: '0.75rem' }}>{ticket.ticket_id}</code></td>
                      <td style={{ maxWidth: '200px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {ticket.title}
                      </td>
                      <td>
                        <span className={`badge ${getStatusBadge(ticket.status || 'OPEN')}`}>
                          {(ticket.status || 'OPEN').replace('_', ' ')}
                        </span>
                      </td>
                      <td>
                        {ticket.ml_priority ? (
                          <span className={`badge badge-${ticket.ml_priority.toLowerCase()}`}>
                            {ticket.ml_priority}
                          </span>
                        ) : (
                          <span style={{ color: 'var(--gray-400)' }}>-</span>
                        )}
                      </td>
                      <td>
                        {ticket.ml_category ? (
                          <span className="badge badge-open">{ticket.ml_category}</span>
                        ) : (
                          <span style={{ color: 'var(--gray-400)' }}>-</span>
                        )}
                      </td>
                      <td>
                        {ticket.ml_final_confidence != null && thresholdLoaded ? (
                          <div style={{ minWidth: '80px' }}>
                            <div className="confidence-bar">
                              <div
                                className={`confidence-fill ${
                                  ticket.ml_final_confidence < confidenceThreshold
                                    ? 'low'
                                    : ticket.ml_final_confidence < confidenceThreshold + 0.22
                                    ? 'medium'
                                    : 'high'
                                }`}
                                style={{ width: `${ticket.ml_final_confidence * 100}%` }}
                              ></div>
                            </div>
                            <span style={{ fontSize: '0.7rem', color: 'var(--gray-500)' }}>
                              {(ticket.ml_final_confidence * 100).toFixed(0)}%
                              {ticket.ml_final_confidence >= confidenceThreshold ? ' ✓' : ' ✗'}
                            </span>
                          </div>
                        ) : ticket.ml_final_confidence != null ? (
                          <span style={{ fontSize: '0.7rem', color: 'var(--gray-400)' }}>
                            {(ticket.ml_final_confidence * 100).toFixed(0)}%…
                          </span>
                        ) : (
                          <span style={{ color: 'var(--gray-400)' }}>-</span>
                        )}
                      </td>
                      <td>
                        {ticket.is_ml_classified ? (
                          ticket.requires_admin_review ? (
                            <span className="badge badge-review">⚠ Review</span>
                          ) : (
                            <span className="badge badge-auto">✓ Auto</span>
                          )
                        ) : (
                          <span style={{ color: 'var(--gray-400)' }}>-</span>
                        )}
                      </td>
                      <td style={{ fontSize: '0.875rem' }}>
                        {ticket.assigned_engineer_name || (
                          <span style={{ color: 'var(--gray-400)' }}>-</span>
                        )}
                      </td>
                      <td style={{ fontSize: '0.75rem', color: 'var(--gray-600)', whiteSpace: 'nowrap' }}>
                        {formatDate(ticket.created_at)}
                      </td>
                      <td>
                        <div className="flex gap-1">
                          <button
                            className="btn btn-secondary"
                            style={{ padding: '0.25rem 0.5rem', fontSize: '0.75rem' }}
                            onClick={e => {
                              e.stopPropagation()
                              setExpandedTicket(
                                expandedTicket === ticket.ticket_id ? null : ticket.ticket_id
                              )
                            }}
                          >
                            {expandedTicket === ticket.ticket_id ? '▲ Hide' : '▼ View'}
                          </button>
                          {ticket.requires_admin_review && (
                            <button
                              className="btn btn-primary"
                              style={{ padding: '0.25rem 0.5rem', fontSize: '0.75rem', background: 'var(--warning)', border: 'none' }}
                              onClick={e => {
                                e.stopPropagation()
                                openReviewModal(ticket)
                              }}
                            >
                              ✏ Review
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                    {expandedTicket === ticket.ticket_id && (
                      <tr key={`${ticket.id}-details`}>
                        <td colSpan={10} style={{ background: 'var(--gray-50)', padding: '1rem' }}>
                          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                            <div>
                              <strong>📝 Description:</strong>
                              <p style={{ marginTop: '0.5rem', whiteSpace: 'pre-wrap', color: 'var(--gray-700)' }}>
                                {ticket.description}
                              </p>
                            </div>
                            <div>
                              {ticket.resolution_summary ? (
                                <div style={{ borderLeft: '4px solid var(--success)', paddingLeft: '1rem' }}>
                                  <strong>✅ Resolution Summary:</strong>
                                  <p style={{ marginTop: '0.5rem', whiteSpace: 'pre-wrap', color: 'var(--gray-700)' }}>
                                    {ticket.resolution_summary}
                                  </p>
                                </div>
                              ) : (
                                <div style={{ color: 'var(--gray-500)', fontStyle: 'italic' }}>
                                  No resolution summary yet (ticket not resolved)
                                </div>
                              )}
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Legend */}
      <div className="card" style={{ marginTop: '1rem' }}>
        <div className="card-header">📖 Understanding This Dashboard</div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem' }}>
          <div>
            <strong style={{ fontSize: '0.85rem' }}>Assignment Status:</strong>
            <div style={{ marginTop: '0.35rem', display: 'flex', flexDirection: 'column', gap: '0.25rem', fontSize: '0.82rem' }}>
              <div><span className="badge badge-auto">✓ Auto</span> — Confidence ≥{thresholdPct}%, automatically assigned to best-fit engineer</div>
              <div><span className="badge badge-review">⚠ Review</span> — Confidence &lt;{thresholdPct}%, needs admin to verify category/priority before routing</div>
            </div>
          </div>
          <div>
            <strong style={{ fontSize: '0.85rem' }}>Confidence Bar Colors:</strong>
            <div style={{ marginTop: '0.35rem', display: 'flex', flexDirection: 'column', gap: '0.25rem', fontSize: '0.82rem' }}>
              <div><span style={{ display: 'inline-block', width: 12, height: 12, background: 'var(--danger)', borderRadius: 2, verticalAlign: 'middle', marginRight: 6 }}></span> Red — Below threshold, low certainty</div>
              <div><span style={{ display: 'inline-block', width: 12, height: 12, background: 'var(--warning)', borderRadius: 2, verticalAlign: 'middle', marginRight: 6 }}></span> Orange — Near threshold, moderate certainty</div>
              <div><span style={{ display: 'inline-block', width: 12, height: 12, background: 'var(--success)', borderRadius: 2, verticalAlign: 'middle', marginRight: 6 }}></span> Green — High confidence, reliable classification</div>
            </div>
          </div>
        </div>
        <div style={{ marginTop: '0.75rem', fontSize: '0.8rem', color: 'var(--gray-500)', borderTop: '1px solid var(--gray-100)', paddingTop: '0.5rem' }}>
          Current ML threshold: <strong>{thresholdLoaded ? `${thresholdPct}%` : 'loading…'}</strong> — Adjust this under <strong>Config → ML Confidence Threshold</strong>
        </div>
      </div>

      {/* ── Review Modal ──────────────────────────────────────────────────────── */}
      {reviewModal && (
        <div
          style={{
            position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)',
            display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000,
          }}
          onClick={closeReviewModal}
        >
          <div
            className="card"
            style={{ width: '500px', maxWidth: '90vw', padding: '1.5rem' }}
            onClick={e => e.stopPropagation()}
          >
            <div className="card-header" style={{ marginBottom: '1rem' }}>
              ✏ Review Ticket — {reviewModal.ticket.ticket_id}
            </div>

            <p style={{ fontSize: '0.875rem', color: 'var(--gray-600)', marginBottom: '1rem' }}>
              ML classified as <strong>{reviewModal.ticket.ml_category}</strong> /{' '}
              <strong>{reviewModal.ticket.ml_priority}</strong> with{' '}
              <strong>{((reviewModal.ticket.ml_final_confidence || 0) * 100).toFixed(0)}%</strong> confidence.
              Approve as-is or correct the classification before routing to assignment.
            </p>

            {reviewModal.error && (
              <div className="alert alert-error" style={{ marginBottom: '1rem' }}>
                {reviewModal.error}
              </div>
            )}

            <div style={{ display: 'grid', gap: '1rem', marginBottom: '1.5rem' }}>
              <div>
                <label style={{ display: 'block', fontWeight: '600', marginBottom: '0.25rem', fontSize: '0.875rem' }}>
                  Category (leave blank to keep ML result)
                </label>
                <select
                  className="form-input"
                  value={reviewModal.approvedCategory}
                  onChange={e =>
                    setReviewModal(prev => prev ? { ...prev, approvedCategory: e.target.value } : null)
                  }
                >
                  <option value="">— keep ML category —</option>
                  {validCategories.map(cat => (
                    <option key={cat} value={cat}>{cat}</option>
                  ))}
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontWeight: '600', marginBottom: '0.25rem', fontSize: '0.875rem' }}>
                  Priority (leave blank to keep ML result)
                </label>
                <select
                  className="form-input"
                  value={reviewModal.approvedPriority}
                  onChange={e =>
                    setReviewModal(prev => prev ? { ...prev, approvedPriority: e.target.value } : null)
                  }
                >
                  <option value="">— keep ML priority —</option>
                  <option value="Low">Low</option>
                  <option value="Medium">Medium</option>
                  <option value="Critical">Critical</option>
                </select>
              </div>
            </div>

            <div className="flex gap-2" style={{ justifyContent: 'flex-end' }}>
              <button
                className="btn btn-secondary"
                onClick={closeReviewModal}
                disabled={reviewModal.submitting}
              >
                Cancel
              </button>
              <button
                className="btn btn-primary"
                onClick={submitReview}
                disabled={reviewModal.submitting}
              >
                {reviewModal.submitting ? 'Submitting…' : '✓ Approve & Route'}
              </button>
            </div>
          </div>
        </div>
      )}
    </Layout>
  )
}
