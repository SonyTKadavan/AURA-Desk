import { useState, useEffect, useCallback } from 'react'
import Layout from '../../components/Layout'
import { useAuth } from '../../context/AuthContext'
import { techLeadService, DepartmentTicket, OverrideRequest } from '../../services/techlead.service'
import { adminService, Engineer } from '../../services/admin.service'

// ─── Types ────────────────────────────────────────────────────────────────────

type TabId = 'all' | 'escalated'

interface ModalState {
  open: boolean
  ticket: DepartmentTicket | null
  newEngineerId: string
  reason: string
  submitting: boolean
  error: string
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function formatDate(iso: string | null): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function StatusBadge({ status }: { status: string | null }) {
  if (!status) return <span className="badge">—</span>
  const map: Record<string, string> = {
    OPEN: 'badge-open',
    IN_PROGRESS: 'badge-in-progress',
    WAITING: 'badge-waiting',
    RESOLVED: 'badge-resolved',
    CLOSED: 'badge-closed',
  }
  return <span className={`badge ${map[status] ?? 'badge-open'}`}>{status.replace('_', ' ')}</span>
}

function PriorityBadge({ priority }: { priority: string | null }) {
  if (!priority) return <span className="badge">—</span>
  const map: Record<string, string> = {
    Low: 'badge-low',
    Medium: 'badge-medium',
    Critical: 'badge-critical',
  }
  return <span className={`badge ${map[priority] ?? 'badge-open'}`}>{priority}</span>
}

function SlaStatus({ responseBreached, resolutionBreached }: { responseBreached: boolean | null; resolutionBreached: boolean | null }) {
  if (resolutionBreached) {
    return <span className="badge badge-critical" title="Resolution SLA breached">● RES</span>
  }
  if (responseBreached) {
    return <span className="badge badge-medium" title="Response SLA breached">● RSP</span>
  }
  return <span style={{ color: 'var(--success)', fontSize: '0.75rem', fontWeight: 500 }}>● OK</span>
}

// ─── Reassign Modal ────────────────────────────────────────────────────────────

interface ReassignModalProps {
  modal: ModalState
  engineers: Engineer[]
  onChange: (patch: Partial<ModalState>) => void
  onSubmit: () => void
  onClose: () => void
}

function ReassignModal({ modal, engineers, onChange, onSubmit, onClose }: ReassignModalProps) {
  if (!modal.open || !modal.ticket) return null

  return (
    <div
      style={{
        position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.45)',
        display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000,
      }}
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
    >
      <div className="card" style={{ width: '480px', maxWidth: '95vw', margin: 0 }}>
        <div className="card-header">Reassign Ticket — {modal.ticket.ticket_id}</div>
        <p style={{ fontSize: '0.875rem', color: 'var(--gray-600)', marginBottom: '1rem' }}>
          {modal.ticket.title}
        </p>

        {modal.error && (
          <div className="alert alert-error" style={{ marginBottom: '1rem' }}>
            {modal.error}
          </div>
        )}

        <div className="form-group">
          <label className="form-label">New Engineer *</label>
          <select
            className="form-input"
            value={modal.newEngineerId}
            onChange={(e) => onChange({ newEngineerId: e.target.value })}
          >
            <option value="">— Select engineer —</option>
            {engineers.map((eng) => (
              <option key={eng.id} value={eng.id}>
                {eng.name} ({eng.department_name})
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Reason * <span style={{ color: 'var(--gray-500)', fontWeight: 400 }}>(required)</span></label>
          <textarea
            className="form-textarea"
            placeholder="Explain the reason for reassignment…"
            value={modal.reason}
            onChange={(e) => onChange({ reason: e.target.value })}
            style={{ minHeight: '80px' }}
          />
        </div>

        <div className="flex gap-1" style={{ justifyContent: 'flex-end', marginTop: '0.5rem' }}>
          <button className="btn btn-secondary" onClick={onClose} disabled={modal.submitting}>
            Cancel
          </button>
          <button
            className="btn btn-primary"
            onClick={onSubmit}
            disabled={modal.submitting || !modal.newEngineerId || !modal.reason.trim()}
          >
            {modal.submitting ? 'Reassigning…' : 'Confirm Reassign'}
          </button>
        </div>
      </div>
    </div>
  )
}

// ─── Ticket Table ─────────────────────────────────────────────────────────────

interface TicketTableProps {
  tickets: DepartmentTicket[]
  onReassign: (ticket: DepartmentTicket) => void
}

function TicketTable({ tickets, onReassign }: TicketTableProps) {
  if (tickets.length === 0) {
    return (
      <div className="alert alert-info" style={{ marginTop: '1rem' }}>
        No tickets found for the current filter.
      </div>
    )
  }

  return (
    <div className="table-container">
      <table>
        <thead>
          <tr>
            <th>Ticket ID</th>
            <th>Title</th>
            <th>Status</th>
            <th>Priority</th>
            <th>Engineer (user ID)</th>
            <th>SLA Response Due</th>
            <th>SLA Resolution Due</th>
            <th>SLA Status</th>
            <th>Escalated</th>
            <th>Action</th>
          </tr>
        </thead>
        <tbody>
          {tickets.map((t) => (
            <tr key={t.ticket_id}>
              <td>
                <code style={{ fontSize: '0.8rem', background: 'var(--gray-100)', padding: '0.1rem 0.35rem', borderRadius: '0.25rem' }}>
                  {t.ticket_id}
                </code>
              </td>
              <td style={{ maxWidth: '220px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
                  title={t.title}>
                {t.title}
              </td>
              <td><StatusBadge status={t.status} /></td>
              <td><PriorityBadge priority={t.ml_priority} /></td>
              <td style={{ color: 'var(--gray-600)', fontSize: '0.875rem' }}>
                {t.assigned_engineer_user_id ? `#${t.assigned_engineer_user_id}` : '—'}
              </td>
              <td style={{ fontSize: '0.8rem', whiteSpace: 'nowrap' }}>{formatDate(t.sla_response_due_at)}</td>
              <td style={{ fontSize: '0.8rem', whiteSpace: 'nowrap' }}>{formatDate(t.sla_resolution_due_at)}</td>
              <td>
                <SlaStatus
                  responseBreached={t.sla_response_breached}
                  resolutionBreached={t.sla_resolution_breached}
                />
              </td>
              <td>
                {t.escalated
                  ? <span className="badge badge-medium">⬆ Escalated</span>
                  : <span style={{ color: 'var(--gray-400)', fontSize: '0.75rem' }}>—</span>}
              </td>
              <td>
                <button
                  className="btn btn-secondary"
                  style={{ fontSize: '0.75rem', padding: '0.25rem 0.6rem' }}
                  onClick={() => onReassign(t)}
                >
                  Reassign
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// ─── Main Dashboard ────────────────────────────────────────────────────────────

export default function TechLeadDashboard() {
  const { user } = useAuth()
  const [activeTab, setActiveTab] = useState<TabId>('all')
  const [allTickets, setAllTickets] = useState<DepartmentTicket[]>([])
  const [escalatedTickets, setEscalatedTickets] = useState<DepartmentTicket[]>([])
  const [engineers, setEngineers] = useState<Engineer[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')

  const [modal, setModal] = useState<ModalState>({
    open: false,
    ticket: null,
    newEngineerId: '',
    reason: '',
    submitting: false,
    error: '',
  })

  // ── Fetch ──────────────────────────────────────────────────────────────────

  const fetchData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [all, escalated, engs] = await Promise.all([
        techLeadService.getDepartmentTickets(),
        techLeadService.getEscalatedOrBreachedTickets(),
        adminService.getEngineers(),
      ])
      setAllTickets(all)
      setEscalatedTickets(escalated)
      setEngineers(engs)
    } catch (err: any) {
      const status = err.response?.status
      if (status === 403) {
        setError('Access denied. This page is restricted to Tech Leads.')
      } else if (status === 401) {
        // The axios interceptor handles redirect to /login
        setError('Session expired. Redirecting to login…')
      } else {
        setError(err.response?.data?.detail || 'Failed to load department tickets. Please try again.')
      }
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchData()
  }, [fetchData])

  // ── Modal helpers ──────────────────────────────────────────────────────────

  const openReassignModal = (ticket: DepartmentTicket) => {
    setModal({ open: true, ticket, newEngineerId: '', reason: '', submitting: false, error: '' })
  }

  const closeModal = () => {
    if (!modal.submitting) {
      setModal(prev => ({ ...prev, open: false, error: '' }))
    }
  }

  const handleModalChange = (patch: Partial<ModalState>) => {
    setModal(prev => ({ ...prev, ...patch }))
  }

  const handleOverrideSubmit = async () => {
    if (!modal.ticket || !modal.newEngineerId || !modal.reason.trim()) return

    setModal(prev => ({ ...prev, submitting: true, error: '' }))

    try {
      const request: OverrideRequest = {
        new_engineer_id: Number(modal.newEngineerId),
        reason: modal.reason.trim(),
      }
      await techLeadService.overrideAssignment(modal.ticket.ticket_id, request)
      setModal({ open: false, ticket: null, newEngineerId: '', reason: '', submitting: false, error: '' })
      showToast('Ticket reassigned successfully.')
      await fetchData()
    } catch (err: any) {
      const detail = err.response?.data?.detail || 'Reassignment failed. Please try again.'
      setModal(prev => ({ ...prev, submitting: false, error: detail }))
    }
  }

  // ── Toast ──────────────────────────────────────────────────────────────────

  const showToast = (msg: string) => {
    setToast(msg)
    setTimeout(() => setToast(''), 4000)
  }

  // ── Tabs ───────────────────────────────────────────────────────────────────

  const tabs: { id: TabId; label: string; count: number }[] = [
    { id: 'all', label: 'All Tickets', count: allTickets.length },
    { id: 'escalated', label: 'Escalated & Breached', count: escalatedTickets.length },
  ]

  const displayedTickets = activeTab === 'all' ? allTickets : escalatedTickets

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <Layout title="Department Overview">
      {/* Toast */}
      {toast && (
        <div className="alert alert-success" style={{ position: 'fixed', top: '1rem', right: '1rem', zIndex: 999, minWidth: '260px' }}>
          {toast}
        </div>
      )}

      {/* Reassign Modal */}
      <ReassignModal
        modal={modal}
        engineers={engineers}
        onChange={handleModalChange}
        onSubmit={handleOverrideSubmit}
        onClose={closeModal}
      />

      {/* Role info strip */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
        <p style={{ color: 'var(--gray-500)', fontSize: '0.875rem' }}>
          Viewing as: <strong>{user?.name}</strong>
          <span className="badge badge-waiting" style={{ marginLeft: '0.5rem' }}>TECH LEAD</span>
          {user?.department && (
            <span className="badge" style={{ marginLeft: '0.5rem', background: 'var(--primary)', color: '#fff' }}>
              {user.department}
            </span>
          )}
        </p>
        <button className="btn btn-secondary" onClick={fetchData} disabled={loading}>
          {loading ? 'Refreshing…' : '↻ Refresh'}
        </button>
      </div>

      {/* Error state */}
      {error && (
        <div className="alert alert-error" style={{ marginBottom: '1rem' }}>
          {error}
          {!error.includes('Access denied') && (
            <button
              className="btn btn-secondary"
              style={{ marginLeft: '1rem', fontSize: '0.75rem', padding: '0.2rem 0.5rem' }}
              onClick={fetchData}
            >
              Retry
            </button>
          )}
        </div>
      )}

      {/* Tabs */}
      <div style={{
        display: 'flex', gap: '0', marginBottom: '0',
        borderBottom: '2px solid var(--gray-200)',
      }}>
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            style={{
              padding: '0.625rem 1.25rem',
              border: 'none',
              borderBottom: activeTab === tab.id ? '2px solid var(--primary)' : '2px solid transparent',
              marginBottom: '-2px',
              background: 'none',
              cursor: 'pointer',
              fontWeight: activeTab === tab.id ? 600 : 400,
              color: activeTab === tab.id ? 'var(--primary)' : 'var(--gray-600)',
              fontSize: '0.9rem',
              transition: 'color 0.15s',
            }}
          >
            {tab.label}
            <span
              className={`badge ${tab.id === 'escalated' && tab.count > 0 ? 'badge-critical' : ''}`}
              style={{ marginLeft: '0.5rem', background: tab.count === 0 ? 'var(--gray-200)' : undefined }}
            >
              {tab.count}
            </span>
          </button>
        ))}
      </div>

      {/* Content area */}
      <div className="card" style={{ marginTop: '0', borderTopLeftRadius: 0, borderTopRightRadius: 0 }}>
        {loading ? (
          <div className="loading">Loading department tickets…</div>
        ) : (
          <TicketTable tickets={displayedTickets} onReassign={openReassignModal} />
        )}
      </div>
    </Layout>
  )
}
