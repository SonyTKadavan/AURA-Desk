import { useState, useEffect } from 'react'
import Layout from '../../components/Layout'
import AdminNav from '../../components/AdminNav'
import { adminService, SLAPolicy, UpdateSLAPolicyRequest } from '../../services/admin.service'

interface RowState {
  response: string
  resolution: string
  saving: boolean
  success: boolean
  error: string
}

const PRIORITY_ORDER = ['Low', 'Medium', 'Critical']

export default function SLAPolicyEditor() {
  const [policies, setPolicies] = useState<SLAPolicy[]>([])
  const [rowState, setRowState] = useState<Record<string, RowState>>({})
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')

  useEffect(() => {
    load()
  }, [])

  const load = async () => {
    setLoading(true)
    setLoadError('')
    try {
      const data = await adminService.getSLAPolicies()
      // Sort by priority order
      const sorted = [...data].sort(
        (a, b) => PRIORITY_ORDER.indexOf(a.priority) - PRIORITY_ORDER.indexOf(b.priority)
      )
      setPolicies(sorted)
      const initial: Record<string, RowState> = {}
      sorted.forEach(p => {
        initial[p.priority] = {
          response: String(p.response_time_minutes),
          resolution: String(p.resolution_time_minutes),
          saving: false,
          success: false,
          error: '',
        }
      })
      setRowState(initial)
    } catch (err: any) {
      setLoadError(err.response?.data?.detail || 'Failed to load SLA policies')
    } finally {
      setLoading(false)
    }
  }

  const updateRow = (priority: string, field: 'response' | 'resolution', value: string) => {
    setRowState(prev => ({
      ...prev,
      [priority]: { ...prev[priority], [field]: value, success: false, error: '' },
    }))
  }

  const save = async (priority: string) => {
    const rs = rowState[priority]
    const response = parseInt(rs.response, 10)
    const resolution = parseInt(rs.resolution, 10)

    if (isNaN(response) || response < 1) {
      setRowState(prev => ({ ...prev, [priority]: { ...prev[priority], error: 'Response time must be a positive integer (minutes)' } }))
      return
    }
    if (isNaN(resolution) || resolution < 1) {
      setRowState(prev => ({ ...prev, [priority]: { ...prev[priority], error: 'Resolution time must be a positive integer (minutes)' } }))
      return
    }
    if (resolution <= response) {
      setRowState(prev => ({ ...prev, [priority]: { ...prev[priority], error: 'Resolution time must be greater than response time' } }))
      return
    }

    setRowState(prev => ({ ...prev, [priority]: { ...prev[priority], saving: true, error: '', success: false } }))
    try {
      const payload: UpdateSLAPolicyRequest = {
        response_time_minutes: response,
        resolution_time_minutes: resolution,
      }
      const updated = await adminService.updateSLAPolicy(priority, payload)
      setPolicies(prev => prev.map(p => (p.priority === priority ? updated : p)))
      setRowState(prev => ({ ...prev, [priority]: { ...prev[priority], saving: false, success: true } }))
      setTimeout(() => {
        setRowState(prev => ({ ...prev, [priority]: { ...prev[priority], success: false } }))
      }, 2500)
    } catch (err: any) {
      setRowState(prev => ({
        ...prev,
        [priority]: { ...prev[priority], saving: false, error: err.response?.data?.detail || 'Save failed' },
      }))
    }
  }

  const priorityColor: Record<string, string> = {
    Low: 'var(--success)',
    Medium: 'var(--warning)',
    Critical: 'var(--danger)',
  }

  return (
    <Layout title="SLA Policy Editor">
      <AdminNav />

      {/* Page Banner */}
      <div className="page-banner">
        <h3>SLA Policy Editor</h3>
        <p>Set response and resolution time targets for each priority level. Tickets exceeding these thresholds trigger SLA breach alerts.</p>
      </div>

      <div className="info-tip">
        💡 <strong>Response time</strong> = time from ticket creation until first engineer contact.
        <strong>Resolution time</strong> = time from creation until ticket is fully resolved.
        All values are in <strong>minutes</strong>.
      </div>

      <div className="card">
        <div className="card-header">⏱ SLA Policies by Priority</div>

        {loadError && <div className="alert alert-error">{loadError}</div>}

        {loading ? (
          <div className="loading">Loading SLA policies…</div>
        ) : (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Priority</th>
                  <th>Response Time (min)</th>
                  <th>Resolution Time (min)</th>
                  <th>Last Updated</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {policies.map(policy => {
                  const rs = rowState[policy.priority] ?? {
                    response: String(policy.response_time_minutes),
                    resolution: String(policy.resolution_time_minutes),
                    saving: false,
                    success: false,
                    error: '',
                  }
                  return (
                    <>
                      <tr key={policy.priority}>
                        <td>
                          <span
                            style={{
                              fontWeight: '700',
                              color: priorityColor[policy.priority] ?? 'var(--gray-700)',
                            }}
                          >
                            {policy.priority}
                          </span>
                        </td>
                        <td>
                          <input
                            type="number"
                            className="form-input"
                            style={{ width: '120px' }}
                            value={rs.response}
                            min={1}
                            onChange={e => updateRow(policy.priority, 'response', e.target.value)}
                          />
                        </td>
                        <td>
                          <input
                            type="number"
                            className="form-input"
                            style={{ width: '120px' }}
                            value={rs.resolution}
                            min={1}
                            onChange={e => updateRow(policy.priority, 'resolution', e.target.value)}
                          />
                        </td>
                        <td style={{ fontSize: '0.8rem', color: 'var(--gray-500)' }}>
                          {policy.updated_at
                            ? new Date(policy.updated_at).toLocaleString()
                            : '—'}
                        </td>
                        <td>
                          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                            <button
                              className="btn btn-primary"
                              style={{ padding: '0.3rem 0.9rem' }}
                              onClick={() => save(policy.priority)}
                              disabled={rs.saving}
                            >
                              {rs.saving ? 'Saving…' : 'Save'}
                            </button>
                            {rs.success && (
                              <span style={{ color: 'var(--success)', fontSize: '0.875rem' }}>✓</span>
                            )}
                          </div>
                        </td>
                      </tr>
                      {rs.error && (
                        <tr key={`${policy.priority}-err`}>
                          <td colSpan={5}>
                            <div style={{ color: 'var(--danger)', fontSize: '0.8rem', paddingBottom: '0.5rem' }}>
                              {rs.error}
                            </div>
                          </td>
                        </tr>
                      )}
                    </>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Layout>
  )
}
