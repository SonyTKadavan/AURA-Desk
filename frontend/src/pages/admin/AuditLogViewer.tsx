import { useState, useEffect, useCallback } from 'react'
import Layout from '../../components/Layout'
import AdminNav from '../../components/AdminNav'
import { adminService, AuditLog, AuditFilters } from '../../services/admin.service'

const HOURS_OPTIONS = [
  { label: 'Last 1 hour', value: 1 },
  { label: 'Last 6 hours', value: 6 },
  { label: 'Last 24 hours', value: 24 },
  { label: 'Last 48 hours', value: 48 },
  { label: 'Last 7 days', value: 168 },
  { label: 'Last 30 days', value: 720 },
]

export default function AuditLogViewer() {
  const [logs, setLogs] = useState<AuditLog[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // Summary stats
  const [summary, setSummary] = useState<{ total_logs: number; action_counts: Record<string, number> } | null>(null)

  // Filters
  const [action, setAction] = useState('')
  const [resourceType, setResourceType] = useState('')
  const [hours, setHours] = useState(24)
  const [limit] = useState(100)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const filters: AuditFilters = { hours, limit }
      if (action.trim()) filters.action = action.trim()
      if (resourceType.trim()) filters.resource_type = resourceType.trim()
      const [data, summaryData] = await Promise.all([
        adminService.getAuditLogs(filters),
        adminService.getAuditSummary(),
      ])
      setLogs(data)
      setSummary(summaryData)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load audit logs')
    } finally {
      setLoading(false)
    }
  }, [action, resourceType, hours, limit])

  useEffect(() => {
    load()
  }, [load])

  const formatTs = (ts: string) =>
    new Date(ts).toLocaleString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })

  const actorColor: Record<string, string> = {
    SYSTEM: 'var(--primary)',
    ADMIN: 'var(--danger)',
    ENGINEER: 'var(--success)',
    USER: 'var(--gray-600)',
  }

  return (
    <Layout title="Audit Log Viewer">
      <AdminNav />

      {/* Page Banner */}
      <div className="page-banner">
        <h3>Audit Trail</h3>
        <p>Track every system action — logins, ticket changes, SLA breaches, config updates, and more.</p>
      </div>

      {/* Summary Stats */}
      {summary && (
        <div style={{ marginBottom: '1.25rem' }}>
          <div className="section-header">
            <h3>📊 Activity Summary</h3>
            <p>Top actions across all audit entries</p>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: `repeat(${Math.min(Object.keys(summary.action_counts).length + 1, 6)}, 1fr)`, gap: '0.75rem', marginBottom: '0.75rem' }}>
            <div className="stat-card text-center">
              <div className="stat-value" style={{ color: 'var(--primary)' }}>{summary.total_logs}</div>
              <div className="stat-label">Total Entries</div>
            </div>
            {Object.entries(summary.action_counts)
              .sort((a, b) => b[1] - a[1])
              .slice(0, 5)
              .map(([actionName, count]) => (
                <div key={actionName} className="stat-card text-center">
                  <div className="stat-value" style={{ color: 'var(--gray-700)' }}>{count}</div>
                  <div className="stat-label" style={{ wordBreak: 'break-word' }}>{actionName.replace(/_/g, ' ')}</div>
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Filters */}
      <div className="card" style={{ marginBottom: '1.25rem' }}>
        <div className="card-header">🔎 Filters</div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1rem' }}>
          <div className="form-group">
            <label className="form-label">Action (contains)</label>
            <input
              type="text"
              className="form-input"
              placeholder="e.g. REVIEW or ASSIGN"
              value={action}
              onChange={e => setAction(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Resource Type</label>
            <input
              type="text"
              className="form-input"
              placeholder="e.g. TICKET or CONFIG"
              value={resourceType}
              onChange={e => setResourceType(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Time Range</label>
            <select
              className="form-input"
              value={hours}
              onChange={e => setHours(parseInt(e.target.value, 10))}
            >
              {HOURS_OPTIONS.map(opt => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Logs Table */}
      <div className="card">
        <div className="card-header">
          📜 Audit Logs
          <span style={{ marginLeft: '0.5rem', fontWeight: '400', fontSize: '0.8rem', color: 'var(--gray-500)' }}>
            ({logs.length} entries)
          </span>
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        {loading ? (
          <div className="loading">Loading audit logs…</div>
        ) : logs.length === 0 ? (
          <div className="empty-state">
            <span style={{ fontSize: '2rem' }}>📜</span>
            <p><strong>No audit entries match</strong></p>
            <p>Try adjusting the filters or expanding the time range.</p>
          </div>
        ) : (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Actor</th>
                  <th>Action</th>
                  <th>Resource</th>
                  <th>Resource ID</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {logs.map(log => (
                  <tr key={log.id}>
                    <td style={{ fontSize: '0.78rem', color: 'var(--gray-600)', whiteSpace: 'nowrap' }}>
                      {formatTs(log.timestamp)}
                    </td>
                    <td>
                      <span
                        style={{
                          fontWeight: '600',
                          fontSize: '0.8rem',
                          color: actorColor[log.actor_type] ?? 'var(--gray-700)',
                        }}
                      >
                        {log.actor_type}
                        {log.actor_id != null && (
                          <span style={{ fontWeight: '400', color: 'var(--gray-500)', marginLeft: '0.25rem' }}>
                            #{log.actor_id}
                          </span>
                        )}
                      </span>
                    </td>
                    <td>
                      <code style={{ fontSize: '0.78rem', background: 'var(--gray-100)', padding: '0.1rem 0.35rem', borderRadius: '4px' }}>
                        {log.action}
                      </code>
                    </td>
                    <td style={{ fontSize: '0.82rem' }}>{log.resource_type}</td>
                    <td>
                      {log.resource_id ? (
                        <code style={{ fontSize: '0.75rem', color: 'var(--gray-600)' }}>{log.resource_id}</code>
                      ) : (
                        <span style={{ color: 'var(--gray-300)' }}>—</span>
                      )}
                    </td>
                    <td style={{ fontSize: '0.8rem', color: 'var(--gray-600)', maxWidth: '280px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {log.details ? (
                        <span title={log.details}>{log.details}</span>
                      ) : (
                        <span style={{ color: 'var(--gray-300)' }}>—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Layout>
  )
}
