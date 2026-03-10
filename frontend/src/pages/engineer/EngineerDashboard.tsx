import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import Layout from '../../components/Layout'
import { ticketService, Ticket } from '../../services/ticket.service'
import { useAuth } from '../../context/AuthContext'

export default function EngineerDashboard() {
  const { user } = useAuth()
  const [tickets, setTickets] = useState<Ticket[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [filter, setFilter] = useState<'all' | 'review'>('all')
  const [, setTick] = useState(0) // forces re-render for live SLA countdown
  
  // Live SLA countdown — re-render every 30 seconds
  useEffect(() => {
    const timer = setInterval(() => setTick(t => t + 1), 30000)
    return () => clearInterval(timer)
  }, [])
  
  useEffect(() => {
    loadTickets()
  }, [])
  
  const loadTickets = async () => {
    try {
      const data = await ticketService.getTickets()
      setTickets(data)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load tickets')
    } finally {
      setLoading(false)
    }
  }
  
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
  
  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  }

  const getTimeRemaining = (dueStr: string) => {
    const now = new Date().getTime()
    const due = new Date(dueStr).getTime()
    const diff = due - now
    const absDiff = Math.abs(diff)
    const mins = Math.floor(absDiff / 60000)
    const hrs = Math.floor(mins / 60)
    const remainMins = mins % 60
    if (hrs > 0) return `${hrs}h ${remainMins}m`
    return `${mins}m`
  }

  const getSlaDisplay = (ticket: Ticket) => {
    if (!ticket.sla_response_due_at) return { label: '-', color: 'var(--gray-400)', bg: 'transparent', detail: '' }

    const resBreach = ticket.sla_response_breached
    const resolBreach = ticket.sla_resolution_breached
    const isClosed = ticket.status === 'RESOLVED' || ticket.status === 'CLOSED'

    // --- Ticket is resolved/closed: show final SLA outcome ---
    if (isClosed) {
      if (resBreach || resolBreach) {
        const which = resBreach && resolBreach ? 'Response & Resolution' : resBreach ? 'Response' : 'Resolution'
        return { label: `❌ SLA Missed`, color: 'white', bg: '#dc2626', detail: `${which} breached` }
      }
      return { label: `✅ SLA Met`, color: '#166534', bg: '#dcfce7', detail: 'Resolved within SLA' }
    }

    // --- Ticket is active: show live countdown ---
    if (resBreach && resolBreach) {
      return { label: '🚨 Both SLAs Breached', color: 'white', bg: '#dc2626', detail: 'Response & Resolution overdue' }
    }
    if (resolBreach) {
      return { label: '🚨 Resolution Overdue', color: 'white', bg: '#dc2626', detail: 'Must resolve immediately' }
    }
    if (resBreach) {
      return { label: '⚠️ Response Overdue', color: 'white', bg: '#ea580c', detail: 'Respond to user now' }
    }

    // Not breached — show nearest deadline
    const resDue = ticket.sla_response_due_at ? new Date(ticket.sla_response_due_at).getTime() : Infinity
    const resolDue = ticket.sla_resolution_due_at ? new Date(ticket.sla_resolution_due_at).getTime() : Infinity
    const now = Date.now()
    const nearestDue = Math.min(resDue, resolDue)
    const remaining = nearestDue - now
    const timeStr = getTimeRemaining(new Date(nearestDue).toISOString())
    const whichSla = nearestDue === resDue ? 'Response' : 'Resolution'

    if (remaining <= 0) {
      return { label: `⚠️ ${whichSla} Due`, color: 'white', bg: '#ea580c', detail: 'Overdue — check needed' }
    }
    if (remaining < 30 * 60 * 1000) { // < 30 min
      return { label: `⏳ ${timeStr} left`, color: '#92400e', bg: '#fef3c7', detail: `${whichSla} due soon` }
    }
    if (remaining < 2 * 60 * 60 * 1000) { // < 2 hours
      return { label: `🕐 ${timeStr} left`, color: '#1e40af', bg: '#dbeafe', detail: `${whichSla} deadline` }
    }
    return { label: `✅ ${timeStr} left`, color: '#166534', bg: '#dcfce7', detail: `${whichSla} deadline` }
  }
  
  const filteredTickets = filter === 'review' 
    ? tickets.filter(t => t.requires_admin_review)
    : tickets
  
  const stats = {
    total: tickets.length,
    needsReview: tickets.filter(t => t.requires_admin_review).length,
    open: tickets.filter(t => t.status === 'OPEN').length,
    inProgress: tickets.filter(t => t.status === 'IN_PROGRESS').length,
    slaBreached: tickets.filter(t => t.sla_response_breached || t.sla_resolution_breached).length,
  }
  
  return (
    <Layout title="Engineer Dashboard">
      {/* Engineer Info */}
      {user?.department && (
        <div className="card" style={{ marginBottom: '1.5rem', background: 'linear-gradient(135deg, var(--primary-50) 0%, var(--gray-50) 100%)', borderLeft: '4px solid var(--primary)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <div style={{ fontSize: '2rem' }}>👤</div>
            <div>
              <div style={{ fontWeight: '600', fontSize: '1.1rem', color: 'var(--gray-800)' }}>{user.name}</div>
              <div style={{ color: 'var(--gray-600)', fontSize: '0.875rem' }}>
                <span className="badge badge-open" style={{ marginRight: '0.5rem' }}>{user.department}</span>
                <span className="badge badge-in-progress">{user.role}</span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Stats */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: '1rem', marginBottom: '1.5rem' }}>
        <div className="card text-center">
          <div style={{ fontSize: '2rem', fontWeight: '700', color: 'var(--primary)' }}>{stats.total}</div>
          <div style={{ color: 'var(--gray-600)', fontSize: '0.875rem' }}>Assigned to Me</div>
        </div>
        <div className="card text-center">
          <div style={{ fontSize: '2rem', fontWeight: '700', color: 'var(--warning)' }}>{stats.needsReview}</div>
          <div style={{ color: 'var(--gray-600)', fontSize: '0.875rem' }}>Needs Review</div>
        </div>
        <div className="card text-center">
          <div style={{ fontSize: '2rem', fontWeight: '700', color: 'var(--gray-700)' }}>{stats.open}</div>
          <div style={{ color: 'var(--gray-600)', fontSize: '0.875rem' }}>Open</div>
        </div>
        <div className="card text-center">
          <div style={{ fontSize: '2rem', fontWeight: '700', color: 'var(--success)' }}>{stats.inProgress}</div>
          <div style={{ color: 'var(--gray-600)', fontSize: '0.875rem' }}>In Progress</div>
        </div>
        <div className="card text-center">
          <div style={{ fontSize: '2rem', fontWeight: '700', color: stats.slaBreached > 0 ? 'var(--danger, #dc2626)' : 'var(--success)' }}>{stats.slaBreached}</div>
          <div style={{ color: 'var(--gray-600)', fontSize: '0.875rem' }}>SLA Breached</div>
        </div>
      </div>
      
      {/* Filter */}
      <div className="flex gap-2 mb-2">
        <button 
          className={`btn ${filter === 'all' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setFilter('all')}
        >
          All Tickets ({stats.total})
        </button>
        <button 
          className={`btn ${filter === 'review' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setFilter('review')}
        >
          Needs Review ({stats.needsReview})
        </button>
      </div>
      
      {error && <div className="alert alert-error">{error}</div>}
      
      {loading ? (
        <div className="loading">Loading tickets...</div>
      ) : filteredTickets.length === 0 ? (
        <div className="card text-center" style={{ padding: '2rem' }}>
          <p style={{ color: 'var(--gray-500)' }}>No tickets found.</p>
        </div>
      ) : (
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>Ticket ID</th>
                <th>Title</th>
                <th>Status</th>
                <th>Priority</th>
                <th>Category</th>
                <th>SLA</th>
                <th>Review</th>
                <th>Created</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {filteredTickets.map((ticket) => (
                <tr key={ticket.id} className="clickable-row">
                  <td><code>{ticket.ticket_id}</code></td>
                  <td>{ticket.title}</td>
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
                    ) : '-'}
                  </td>
                  <td>
                    {ticket.ml_category ? (
                      <span className="badge badge-open">{ticket.ml_category}</span>
                    ) : '-'}
                  </td>
                  <td>
                    {(() => {
                      const sla = getSlaDisplay(ticket)
                      if (sla.label === '-') return <span style={{ color: 'var(--gray-400)' }}>-</span>
                      return (
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
                          <span className="badge" style={{ background: sla.bg, color: sla.color, fontSize: '0.75rem', whiteSpace: 'nowrap' }}>{sla.label}</span>
                          {sla.detail && <span style={{ fontSize: '0.65rem', color: 'var(--gray-500)' }}>{sla.detail}</span>}
                        </div>
                      )
                    })()}
                  </td>
                  <td>
                    {ticket.requires_admin_review ? (
                      <span className="badge badge-review">⚠ Review</span>
                    ) : (
                      <span className="badge badge-auto">✓ Auto</span>
                    )}
                  </td>
                  <td style={{ fontSize: '0.875rem', color: 'var(--gray-600)' }}>
                    {formatDate(ticket.created_at)}
                  </td>
                  <td>
                    <Link to={`/engineer/ticket/${ticket.ticket_id}`} className="btn btn-secondary">
                      View
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Layout>
  )
}
