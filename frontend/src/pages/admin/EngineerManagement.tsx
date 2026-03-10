import { useState, useEffect } from 'react'
import Layout from '../../components/Layout'
import AdminNav from '../../components/AdminNav'
import { adminService, Engineer, Department, Skill, CreateEngineerRequest, UpdateEngineerRequest } from '../../services/admin.service'

interface EditModalState {
  engineer: Engineer
  department_id: number
  skill_ids: number[]
  max_tickets: number
  saving: boolean
  error: string
}
export default function EngineerManagement() {
  const [engineers, setEngineers] = useState<Engineer[]>([])
  const [departments, setDepartments] = useState<Department[]>([])
  const [skills, setSkills] = useState<Skill[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  
  // Form state
  const [showForm, setShowForm] = useState(false)
  const [formData, setFormData] = useState<CreateEngineerRequest>({
    email: '',
    name: '',
    password: '',
    department_id: 0,
    skill_ids: [],
    max_tickets: 10
  })
  const [submitting, setSubmitting] = useState(false)
  const [editModal, setEditModal] = useState<EditModalState | null>(null)
  
  useEffect(() => {
    loadData()
  }, [])
  
  const loadData = async () => {
    try {
      const [engineersData, departmentsData, skillsData] = await Promise.all([
        adminService.getEngineers(),
        adminService.getDepartments(),
        adminService.getSkills()
      ])
      setEngineers(engineersData)
      setDepartments(departmentsData)
      setSkills(skillsData)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load data')
    } finally {
      setLoading(false)
    }
  }
  
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    
    if (!formData.email || !formData.name || !formData.password || !formData.department_id) {
      setError('Please fill in all required fields')
      return
    }
    
    setSubmitting(true)
    try {
      await adminService.createEngineer(formData)
      setSuccess('Engineer created successfully!')
      setFormData({
        email: '',
        name: '',
        password: '',
        department_id: 0,
        skill_ids: [],
        max_tickets: 10
      })
      setShowForm(false)
      await loadData()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create engineer')
    } finally {
      setSubmitting(false)
    }
  }
  
  const toggleSkill = (skillId: number) => {
    setFormData(prev => ({
      ...prev,
      skill_ids: prev.skill_ids.includes(skillId)
        ? prev.skill_ids.filter(id => id !== skillId)
        : [...prev.skill_ids, skillId]
    }))
  }

  const openEditModal = (eng: Engineer) => {
    setEditModal({
      engineer: eng,
      department_id: eng.department_id,
      skill_ids: skills.filter(s => eng.skills.includes(s.name)).map(s => s.id),
      max_tickets: eng.max_tickets,
      saving: false,
      error: '',
    })
  }

  const closeEditModal = () => setEditModal(null)

  const submitEdit = async () => {
    if (!editModal) return
    if (!editModal.department_id) {
      setEditModal(prev => prev ? { ...prev, error: 'Please select a department' } : null)
      return
    }
    setEditModal(prev => prev ? { ...prev, saving: true, error: '' } : null)
    const data: UpdateEngineerRequest = {
      department_id: editModal.department_id,
      skill_ids: editModal.skill_ids,
      max_tickets: editModal.max_tickets,
    }
    try {
      await adminService.updateEngineer(editModal.engineer.id, data)
      closeEditModal()
      await loadData()
    } catch (err: any) {
      setEditModal(prev => prev ? { ...prev, saving: false, error: err.response?.data?.detail || 'Update failed' } : null)
    }
  }

  const toggleEditSkill = (skillId: number) => {
    setEditModal(prev =>
      prev
        ? {
            ...prev,
            skill_ids: prev.skill_ids.includes(skillId)
              ? prev.skill_ids.filter(id => id !== skillId)
              : [...prev.skill_ids, skillId],
          }
        : null
    )
  }

  const handleToggleAvailability = async (eng: Engineer) => {
    try {
      await adminService.updateEngineerAvailability(eng.id, !eng.is_available)
      await loadData()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to update availability')
    }
  }

  const handleToggleRole = async (eng: Engineer) => {
    const isCurrentlyTechLead = eng.role === 'TECH_LEAD'
    const action = isCurrentlyTechLead ? 'demote to Engineer' : 'promote to Tech Lead'
    if (!window.confirm(`Are you sure you want to ${action} "${eng.name}"?`)) return
    try {
      setError('')
      setSuccess('')
      await adminService.promoteEngineer(eng.id, !isCurrentlyTechLead)
      setSuccess(`${eng.name} ${isCurrentlyTechLead ? 'demoted to Engineer' : 'promoted to Tech Lead'} successfully!`)
      await loadData()
    } catch (err: any) {
      setError(err.response?.data?.detail || `Failed to ${action}`)
    }
  }
  
  return (
    <Layout title="Engineer Management">
      <AdminNav />

      {/* Page Banner */}
      <div className="page-banner">
        <h3>Engineer Management</h3>
        <p>Create new accounts, assign departments &amp; skills, and manage availability. Promote engineers to Tech Lead to oversee a department.</p>
      </div>

      <div className="flex justify-end mb-2">
        <button 
          className="btn btn-primary"
          onClick={() => setShowForm(!showForm)}
        >
          {showForm ? 'Cancel' : '+ Add Engineer'}
        </button>
      </div>
      
      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}
      
      {/* Create Engineer Form */}
      {showForm && (
        <div className="card" style={{ marginBottom: '1.5rem' }}>
          <div className="card-header">➕ Create New Engineer</div>
          <form onSubmit={handleSubmit}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
              <div className="form-group">
                <label className="form-label">Full Name *</label>
                <input
                  type="text"
                  className="form-input"
                  value={formData.name}
                  onChange={e => setFormData(prev => ({ ...prev, name: e.target.value }))}
                  placeholder="Engineer's full name"
                  required
                />
              </div>
              
              <div className="form-group">
                <label className="form-label">Email *</label>
                <input
                  type="email"
                  className="form-input"
                  value={formData.email}
                  onChange={e => setFormData(prev => ({ ...prev, email: e.target.value }))}
                  placeholder="engineer@company.com"
                  required
                />
              </div>
              
              <div className="form-group">
                <label className="form-label">Password *</label>
                <input
                  type="password"
                  className="form-input"
                  value={formData.password}
                  onChange={e => setFormData(prev => ({ ...prev, password: e.target.value }))}
                  placeholder="Initial password"
                  required
                />
              </div>
              
              <div className="form-group">
                <label className="form-label">Department *</label>
                <select
                  className="form-input"
                  value={formData.department_id}
                  onChange={e => setFormData(prev => ({ ...prev, department_id: parseInt(e.target.value) }))}
                  required
                >
                  <option value={0}>-- Select Department --</option>
                  {departments.map(dept => (
                    <option key={dept.id} value={dept.id}>{dept.name}</option>
                  ))}
                </select>
              </div>
              
              <div className="form-group">
                <label className="form-label">Max Tickets</label>
                <input
                  type="number"
                  className="form-input"
                  value={formData.max_tickets}
                  onChange={e => setFormData(prev => ({ ...prev, max_tickets: parseInt(e.target.value) || 10 }))}
                  min={1}
                  max={50}
                />
              </div>
            </div>
            
            <div className="form-group" style={{ marginTop: '1rem' }}>
              <label className="form-label">Skills (click to select)</label>
              <div className="flex gap-1" style={{ flexWrap: 'wrap' }}>
                {skills.map(skill => (
                  <button
                    type="button"
                    key={skill.id}
                    className={`btn ${formData.skill_ids.includes(skill.id) ? 'btn-primary' : 'btn-secondary'}`}
                    onClick={() => toggleSkill(skill.id)}
                    style={{ padding: '0.25rem 0.75rem', fontSize: '0.875rem' }}
                  >
                    {skill.name}
                  </button>
                ))}
              </div>
            </div>
            
            <div style={{ marginTop: '1rem' }}>
              <button type="submit" className="btn btn-success" disabled={submitting}>
                {submitting ? 'Creating...' : 'Create Engineer'}
              </button>
            </div>
          </form>
        </div>
      )}
      
      {/* Department Summary */}
      <div className="section-header">
        <h3>🏢 Departments Overview</h3>
        <p>Engineer distribution by department</p>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: '0.5rem', marginBottom: '1.5rem' }}>
        {departments.map(dept => (
          <div key={dept.id} className="stat-card text-center">
            <div className="stat-value" style={{ color: 'var(--primary)' }}>{dept.engineer_count}</div>
            <div className="stat-label">{dept.name}</div>
          </div>
        ))}
      </div>
      
      {/* Engineers Table */}
      <div className="card">
        <div className="card-header">👷 All Engineers ({engineers.length})</div>
        
        {loading ? (
          <div className="loading">Loading engineers...</div>
        ) : engineers.length === 0 ? (
          <div className="empty-state">
            <span style={{ fontSize: '2rem' }}>👷</span>
            <p><strong>No engineers yet</strong></p>
            <p>Click "Add Engineer" above to create the first engineer account.</p>
          </div>
        ) : (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Department</th>
                  <th>Skills</th>
                  <th>Active Tickets</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {engineers.map((eng) => (
                  <tr key={eng.id}>
                    <td style={{ fontWeight: '500' }}>
                      {eng.name}
                      {eng.role === 'TECH_LEAD' && (
                        <span className="badge badge-waiting" style={{ marginLeft: '0.35rem', fontSize: '0.6rem' }}>TL</span>
                      )}
                    </td>
                    <td style={{ fontSize: '0.875rem', color: 'var(--gray-600)' }}>{eng.email}</td>
                    <td>
                      <span className={`badge ${eng.role === 'TECH_LEAD' ? 'badge-waiting' : 'badge-in-progress'}`} style={{ fontSize: '0.75rem' }}>
                        {eng.role === 'TECH_LEAD' ? '⭐ Tech Lead' : 'Engineer'}
                      </span>
                    </td>
                    <td>
                      <span className="badge badge-open">{eng.department_name}</span>
                    </td>
                    <td>
                      <div className="flex gap-1" style={{ flexWrap: 'wrap' }}>
                        {eng.skills.length > 0 ? (
                          eng.skills.map((skill, idx) => (
                            <span key={idx} className="badge badge-in-progress" style={{ fontSize: '0.7rem' }}>
                              {skill}
                            </span>
                          ))
                        ) : (
                          <span style={{ color: 'var(--gray-400)', fontSize: '0.875rem' }}>No skills</span>
                        )}
                      </div>
                    </td>
                    <td style={{ textAlign: 'center' }}>
                      <span style={{ fontWeight: '600' }}>{eng.current_ticket_count}</span>
                      <span style={{ color: 'var(--gray-400)' }}>/{eng.max_tickets}</span>
                    </td>
                    <td>
                      {eng.is_available ? (
                        <span className="badge badge-resolved">Available</span>
                      ) : (
                        <span className="badge badge-closed">Unavailable</span>
                      )}
                    </td>
                    <td>
                      <div className="flex gap-1" style={{ flexWrap: 'wrap' }}>
                        <button
                          className={`btn ${eng.is_available ? 'btn-secondary' : 'btn-primary'}`}
                          style={{ padding: '0.25rem 0.5rem', fontSize: '0.7rem' }}
                          onClick={() => handleToggleAvailability(eng)}
                        >
                          {eng.is_available ? 'Set Unavailable' : 'Set Available'}
                        </button>
                        <button
                          className="btn btn-secondary"
                          style={{ padding: '0.25rem 0.5rem', fontSize: '0.7rem' }}
                          onClick={() => openEditModal(eng)}
                        >
                          ✎ Edit
                        </button>
                        <button
                          className={`btn ${eng.role === 'TECH_LEAD' ? 'btn-secondary' : 'btn-primary'}`}
                          style={{
                            padding: '0.25rem 0.5rem',
                            fontSize: '0.7rem',
                            background: eng.role === 'TECH_LEAD' ? undefined : 'var(--warning)',
                            border: eng.role === 'TECH_LEAD' ? undefined : 'none',
                          }}
                          onClick={() => handleToggleRole(eng)}
                        >
                          {eng.role === 'TECH_LEAD' ? '↓ Demote' : '⭐ Make Tech Lead'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* ── Edit Engineer Modal ──────────────────────────────────────────────── */}
      {editModal && (
        <div className="modal-overlay" onClick={closeEditModal}>
          <div className="modal-content" style={{ width: '520px' }} onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h3>✎ Edit Engineer</h3>
              <p style={{ margin: 0, fontSize: '0.82rem', color: 'var(--gray-500)' }}>
                Updating department, skills and capacity for <strong>{editModal.engineer.name}</strong>
              </p>
            </div>

            {editModal.error && (
              <div className="alert alert-error" style={{ marginBottom: '1rem' }}>{editModal.error}</div>
            )}

            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', padding: '1rem 0' }}>
              <div className="form-group">
                <label className="form-label">Department</label>
                <select
                  className="form-input"
                  value={editModal.department_id}
                  onChange={e => setEditModal(prev => prev ? { ...prev, department_id: parseInt(e.target.value, 10) } : null)}
                >
                  <option value={0}>-- Select Department --</option>
                  {departments.map(dept => (
                    <option key={dept.id} value={dept.id}>{dept.name}</option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Max Tickets</label>
                <input
                  type="number"
                  className="form-input"
                  style={{ maxWidth: '120px' }}
                  value={editModal.max_tickets}
                  min={1}
                  max={50}
                  onChange={e => setEditModal(prev => prev ? { ...prev, max_tickets: parseInt(e.target.value, 10) || 10 } : null)}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Skills (click to toggle)</label>
                <div className="flex gap-1" style={{ flexWrap: 'wrap', marginTop: '0.25rem' }}>
                  {skills.map(skill => (
                    <button
                      type="button"
                      key={skill.id}
                      className={`btn ${editModal.skill_ids.includes(skill.id) ? 'btn-primary' : 'btn-secondary'}`}
                      onClick={() => toggleEditSkill(skill.id)}
                      style={{ padding: '0.25rem 0.75rem', fontSize: '0.875rem' }}
                    >
                      {skill.name}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="modal-footer">
              <button className="btn btn-secondary" onClick={closeEditModal} disabled={editModal.saving}>
                Cancel
              </button>
              <button className="btn btn-primary" onClick={submitEdit} disabled={editModal.saving}>
                {editModal.saving ? 'Saving…' : '✓ Save Changes'}
              </button>
            </div>
          </div>
        </div>
      )}
    </Layout>
  )
}
