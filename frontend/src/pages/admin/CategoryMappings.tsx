import { useState, useEffect } from 'react'
import Layout from '../../components/Layout'
import AdminNav from '../../components/AdminNav'
import { adminService, CategoryMapping, Department } from '../../services/admin.service'

interface RowState {
  department_id: number
  saving: boolean
  success: boolean
  error: string
}

export default function CategoryMappings() {
  const [mappings, setMappings] = useState<CategoryMapping[]>([])
  const [departments, setDepartments] = useState<Department[]>([])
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
      const [mappingsData, deptsData] = await Promise.all([
        adminService.getCategoryMappings(),
        adminService.getDepartments(),
      ])
      const sorted = [...mappingsData].sort((a, b) => a.category.localeCompare(b.category))
      setMappings(sorted)
      setDepartments(deptsData)
      const initial: Record<string, RowState> = {}
      sorted.forEach(m => {
        initial[m.category] = {
          department_id: m.department_id,
          saving: false,
          success: false,
          error: '',
        }
      })
      setRowState(initial)
    } catch (err: any) {
      setLoadError(err.response?.data?.detail || 'Failed to load mappings')
    } finally {
      setLoading(false)
    }
  }

  const updateRow = (category: string, department_id: number) => {
    setRowState(prev => ({
      ...prev,
      [category]: { ...prev[category], department_id, success: false, error: '' },
    }))
  }

  const save = async (category: string) => {
    const rs = rowState[category]
    if (!rs.department_id) {
      setRowState(prev => ({ ...prev, [category]: { ...prev[category], error: 'Please select a department' } }))
      return
    }

    setRowState(prev => ({ ...prev, [category]: { ...prev[category], saving: true, error: '', success: false } }))
    try {
      const updated = await adminService.updateCategoryMapping(category, { department_id: rs.department_id })
      setMappings(prev => prev.map(m => (m.category === category ? updated : m)))
      setRowState(prev => ({ ...prev, [category]: { ...prev[category], saving: false, success: true } }))
      setTimeout(() => {
        setRowState(prev => ({ ...prev, [category]: { ...prev[category], success: false } }))
      }, 2500)
    } catch (err: any) {
      setRowState(prev => ({
        ...prev,
        [category]: { ...prev[category], saving: false, error: err.response?.data?.detail || 'Save failed' },
      }))
    }
  }

  return (
    <Layout title="Category → Department Mappings">
      <AdminNav />

      {/* Page Banner */}
      <div className="page-banner">
        <h3>Category → Department Routing</h3>
        <p>Map each ML-classified ticket category to a department. When a ticket is classified, it gets routed to the matching department's engineers.</p>
      </div>

      <div className="info-tip">
        💡 Changes take effect immediately for <strong>newly assigned tickets</strong>.
        Existing ticket assignments are not affected.
      </div>

      <div className="card">
        <div className="card-header">🗂 Category → Department Routing</div>

        {loadError && <div className="alert alert-error">{loadError}</div>}

        {loading ? (
          <div className="loading">Loading mappings…</div>
        ) : mappings.length === 0 ? (
          <div className="empty-state">
            <span style={{ fontSize: '2rem' }}>🗂</span>
            <p><strong>No category mappings configured yet</strong></p>
            <p>Category mappings are created automatically when the ML model classifies its first tickets.</p>
          </div>
        ) : (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Category</th>
                  <th>Routed To Department</th>
                  <th>Last Updated</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {mappings.map(mapping => {
                  const rs = rowState[mapping.category] ?? {
                    department_id: mapping.department_id,
                    saving: false,
                    success: false,
                    error: '',
                  }
                  return (
                    <>
                      <tr key={mapping.category}>
                        <td>
                          <span className="badge badge-open">{mapping.category}</span>
                        </td>
                        <td>
                          <select
                            className="form-input"
                            style={{ maxWidth: '220px' }}
                            value={rs.department_id}
                            onChange={e => updateRow(mapping.category, parseInt(e.target.value, 10))}
                          >
                            <option value={0}>-- Select Department --</option>
                            {departments.map(dept => (
                              <option key={dept.id} value={dept.id}>
                                {dept.name}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td style={{ fontSize: '0.8rem', color: 'var(--gray-500)' }}>
                          {mapping.updated_at
                            ? new Date(mapping.updated_at).toLocaleString()
                            : '—'}
                        </td>
                        <td>
                          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                            <button
                              className="btn btn-primary"
                              style={{ padding: '0.3rem 0.9rem' }}
                              onClick={() => save(mapping.category)}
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
                        <tr key={`${mapping.category}-err`}>
                          <td colSpan={4}>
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
