import { useState, useEffect, useMemo } from 'react'
import { Link } from 'react-router-dom'
import Layout from '../../components/Layout'
import { ticketService, Ticket } from '../../services/ticket.service'

type FilterKey = 'ALL' | 'OPEN' | 'IN_PROGRESS' | 'RESOLVED' | 'CLOSED'

export default function UserDashboard() {
  const [tickets, setTickets] = useState<Ticket[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState<FilterKey>('ALL')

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

  /* ---------- derived ---------- */
  const stats = useMemo(() => {
    const total = tickets.length
    const open = tickets.filter(t => t.status === 'OPEN' || t.status === 'WAITING').length
    const inProgress = tickets.filter(t => t.status === 'IN_PROGRESS').length
    const resolved = tickets.filter(t => t.status === 'RESOLVED' || t.status === 'CLOSED').length
    return { total, open, inProgress, resolved }
  }, [tickets])

  const filtered = useMemo(() => {
    let list = tickets
    if (filter !== 'ALL') {
      if (filter === 'OPEN')         list = list.filter(t => t.status === 'OPEN' || t.status === 'WAITING')
      else if (filter === 'RESOLVED') list = list.filter(t => t.status === 'RESOLVED' || t.status === 'CLOSED')
      else                            list = list.filter(t => t.status === filter)
    }
    if (search.trim()) {
      const q = search.toLowerCase()
      list = list.filter(t =>
        t.title.toLowerCase().includes(q) ||
        t.ticket_id.toLowerCase().includes(q) ||
        (t.ml_category || '').toLowerCase().includes(q)
      )
    }
    return list
  }, [tickets, filter, search])

  /* ---------- helpers ---------- */
  const getStatusBadge = (status: string) => {
    const badges: Record<string, string> = {
      OPEN: 'badge-open', IN_PROGRESS: 'badge-in-progress',
      WAITING: 'badge-waiting', RESOLVED: 'badge-resolved', CLOSED: 'badge-closed',
    }
    return badges[status] || 'badge-open'
  }

  const statusBarClass = (status: string) => {
    const map: Record<string, string> = {
      OPEN: 'open', IN_PROGRESS: 'in-progress',
      WAITING: 'waiting', RESOLVED: 'resolved', CLOSED: 'closed',
    }
    return map[status] || 'open'
  }

  const formatDate = (dateStr: string) =>
    new Date(dateStr).toLocaleDateString('en-US', {
      month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
    })

  const filters: { key: FilterKey; label: string }[] = [
    { key: 'ALL', label: 'All' },
    { key: 'OPEN', label: 'Open' },
    { key: 'IN_PROGRESS', label: 'In Progress' },
    { key: 'RESOLVED', label: 'Resolved' },
  ]

  /* ---------- render ---------- */
  return (
    <Layout title="My Tickets">
      {/* subtitle + CTA */}
      <div className="flex justify-between items-center mb-2">
        <p style={{ color: '#64748b', fontSize: '0.92rem' }}>
          Track, manage and create your support requests
        </p>
        <Link to="/user/create-ticket" className="btn btn-primary" style={{ borderRadius: 10, fontWeight: 600 }}>
          + New Ticket
        </Link>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <div className="loading">Loading tickets...</div>
      ) : (
        <>
          {/* stats row */}
          <div className="user-stats-row">
            <div className="user-stat-card">
              <div className="user-stat-icon total">📋</div>
              <div className="user-stat-info">
                <div className="user-stat-value">{stats.total}</div>
                <div className="user-stat-label">Total</div>
              </div>
            </div>
            <div className="user-stat-card">
              <div className="user-stat-icon open">🕐</div>
              <div className="user-stat-info">
                <div className="user-stat-value">{stats.open}</div>
                <div className="user-stat-label">Open</div>
              </div>
            </div>
            <div className="user-stat-card">
              <div className="user-stat-icon progress">⚙️</div>
              <div className="user-stat-info">
                <div className="user-stat-value">{stats.inProgress}</div>
                <div className="user-stat-label">In Progress</div>
              </div>
            </div>
            <div className="user-stat-card">
              <div className="user-stat-icon resolved">✅</div>
              <div className="user-stat-info">
                <div className="user-stat-value">{stats.resolved}</div>
                <div className="user-stat-label">Resolved</div>
              </div>
            </div>
          </div>

          {/* toolbar: search + filter tabs */}
          <div className="user-toolbar">
            <div className="user-search-box">
              <span className="user-search-icon">🔍</span>
              <input
                type="text"
                placeholder="Search tickets..."
                value={search}
                onChange={e => setSearch(e.target.value)}
              />
            </div>
            <div className="user-filter-tabs">
              {filters.map(f => (
                <button
                  key={f.key}
                  className={`user-filter-tab${filter === f.key ? ' active' : ''}`}
                  onClick={() => setFilter(f.key)}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>

          {/* ticket list */}
          {filtered.length === 0 ? (
            tickets.length === 0 ? (
              <div className="user-empty-state">
                <span className="user-empty-icon">📭</span>
                <div className="user-empty-title">No tickets yet</div>
                <div className="user-empty-text">Create your first support ticket to get started.</div>
                <Link to="/user/create-ticket" className="btn btn-primary" style={{ borderRadius: 10 }}>
                  Create Your First Ticket
                </Link>
              </div>
            ) : (
              <div className="user-empty-state">
                <span className="user-empty-icon">🔍</span>
                <div className="user-empty-title">No matching tickets</div>
                <div className="user-empty-text">Try adjusting your search or filter criteria.</div>
              </div>
            )
          ) : (
            <div className="user-ticket-list">
              {filtered.map(ticket => (
                <Link
                  key={ticket.id}
                  to={`/user/ticket/${ticket.ticket_id}`}
                  className="user-ticket-card"
                >
                  <div className={`user-ticket-status-bar ${statusBarClass(ticket.status || 'OPEN')}`} />
                  <div className="user-ticket-main">
                    <div className="user-ticket-title">{ticket.title}</div>
                    <div className="user-ticket-meta">
                      <span className="user-ticket-id">{ticket.ticket_id}</span>
                      <span className="user-ticket-dot" />
                      <span>{formatDate(ticket.created_at)}</span>
                      {ticket.ml_category && (
                        <>
                          <span className="user-ticket-dot" />
                          <span>{ticket.ml_category}</span>
                        </>
                      )}
                    </div>
                  </div>
                  <div className="user-ticket-badges">
                    <span className={`badge ${getStatusBadge(ticket.status || 'OPEN')}`}>
                      {(ticket.status || 'OPEN').replace('_', ' ')}
                    </span>
                    {ticket.ml_priority && (
                      <span className={`badge badge-${ticket.ml_priority.toLowerCase()}`}>
                        {ticket.ml_priority}
                      </span>
                    )}
                  </div>
                  <span className="user-ticket-arrow">›</span>
                </Link>
              ))}
            </div>
          )}
        </>
      )}
    </Layout>
  )
}
