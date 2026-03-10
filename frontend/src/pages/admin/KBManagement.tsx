import { useState, useEffect, useCallback } from 'react'
import Layout from '../../components/Layout'
import AdminNav from '../../components/AdminNav'
import {
  adminService,
  KBArticle,
  ResolvedTicketForKB,
} from '../../services/admin.service'

type Tab = 'resolved' | 'articles'
type ArticleFilter = 'all' | 'PENDING' | 'APPROVED' | 'REJECTED'

export default function KBManagement() {
  const [tab, setTab] = useState<Tab>('resolved')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  // Resolved tickets eligible for KB
  const [resolvedTickets, setResolvedTickets] = useState<ResolvedTicketForKB[]>([])

  // KB articles
  const [articles, setArticles] = useState<KBArticle[]>([])
  const [articleFilter, setArticleFilter] = useState<ArticleFilter>('all')

  // Create modal
  const [createModal, setCreateModal] = useState<{
    ticket: ResolvedTicketForKB
    title: string
    problem: string
    resolution: string
    category: string
    tags: string
    submitting: boolean
  } | null>(null)

  // Edit modal
  const [editModal, setEditModal] = useState<{
    article: KBArticle
    title: string
    problem: string
    resolution: string
    category: string
    tags: string
    submitting: boolean
  } | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [resolved, arts] = await Promise.all([
        adminService.getResolvedTicketsForKB(),
        adminService.getKBArticles(),
      ])
      setResolvedTickets(resolved)
      setArticles(arts)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load KB data')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const showSuccess = (msg: string) => {
    setSuccess(msg)
    setTimeout(() => setSuccess(''), 3000)
  }

  // ── Create article from resolved ticket ─────────────────────────────────────
  const openCreateModal = (ticket: ResolvedTicketForKB) => {
    setCreateModal({
      ticket,
      title: ticket.title,
      problem: ticket.description,
      resolution: ticket.resolution_summary || '',
      category: ticket.ml_category || '',
      tags: '',
      submitting: false,
    })
  }

  const submitCreate = async () => {
    if (!createModal) return
    setCreateModal(prev => prev ? { ...prev, submitting: true } : null)
    try {
      await adminService.createKBArticle({
        source_ticket_id: createModal.ticket.ticket_id,
        title: createModal.title,
        problem: createModal.problem,
        resolution: createModal.resolution,
        category: createModal.category || undefined,
        tags: createModal.tags || undefined,
      })
      setCreateModal(null)
      showSuccess('KB article created successfully')
      await load()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create KB article')
      setCreateModal(prev => prev ? { ...prev, submitting: false } : null)
    }
  }

  // ── Approve / Reject ────────────────────────────────────────────────────────
  const approveArticle = async (id: number) => {
    try {
      await adminService.approveKBArticle(id)
      showSuccess('Article approved')
      await load()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Approve failed')
    }
  }

  const rejectArticle = async (id: number) => {
    try {
      await adminService.rejectKBArticle(id)
      showSuccess('Article rejected')
      await load()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Reject failed')
    }
  }

  // ── Edit ────────────────────────────────────────────────────────────────────
  const openEditModal = (article: KBArticle) => {
    setEditModal({
      article,
      title: article.title,
      problem: article.problem,
      resolution: article.resolution,
      category: article.category || '',
      tags: article.tags || '',
      submitting: false,
    })
  }

  const submitEdit = async () => {
    if (!editModal) return
    setEditModal(prev => prev ? { ...prev, submitting: true } : null)
    try {
      await adminService.updateKBArticle(editModal.article.id, {
        title: editModal.title,
        problem: editModal.problem,
        resolution: editModal.resolution,
        category: editModal.category || undefined,
        tags: editModal.tags || undefined,
      })
      setEditModal(null)
      showSuccess('Article updated')
      await load()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Update failed')
      setEditModal(prev => prev ? { ...prev, submitting: false } : null)
    }
  }

  // ── Delete ──────────────────────────────────────────────────────────────────
  const deleteArticle = async (id: number, kbId: string) => {
    if (!window.confirm(`Delete KB article ${kbId}? This cannot be undone.`)) return
    try {
      await adminService.deleteKBArticle(id)
      showSuccess(`Article ${kbId} deleted`)
      await load()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Delete failed')
    }
  }

  // ── Filtered articles ───────────────────────────────────────────────────────
  const filteredArticles =
    articleFilter === 'all' ? articles : articles.filter(a => a.status === articleFilter)

  const pendingCount = articles.filter(a => a.status === 'PENDING').length
  const approvedCount = articles.filter(a => a.status === 'APPROVED').length
  const rejectedCount = articles.filter(a => a.status === 'REJECTED').length

  const formatDate = (d?: string) =>
    d
      ? new Date(d).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' })
      : '—'

  const statusBadge = (s: string) => {
    const map: Record<string, { cls: string; label: string }> = {
      PENDING: { cls: 'badge-waiting', label: '⏳ Pending' },
      APPROVED: { cls: 'badge-resolved', label: '✓ Approved' },
      REJECTED: { cls: 'badge-closed', label: '✗ Rejected' },
    }
    const b = map[s] || { cls: '', label: s }
    return <span className={`badge ${b.cls}`}>{b.label}</span>
  }

  return (
    <Layout title="Knowledge Base Management">
      <AdminNav />

      {/* Page Banner */}
      <div className="page-banner">
        <h3>Manage Your Knowledge Base</h3>
        <p>Convert resolved tickets into reusable KB articles that help users self-serve and assist engineers with solutions.</p>
      </div>

      {/* Workflow Guide */}
      <div className="workflow-guide">
        <h4>📚 How KB Articles Work</h4>
        <div className="workflow-steps">
          <div className="workflow-step">
            <span className="step-num">1</span>
            <span>Engineer resolves a ticket with a summary</span>
          </div>
          <div className="workflow-step">
            <span className="step-arrow">→</span>
          </div>
          <div className="workflow-step">
            <span className="step-num">2</span>
            <span>Admin clicks "Add to KB" from resolved tickets</span>
          </div>
          <div className="workflow-step">
            <span className="step-arrow">→</span>
          </div>
          <div className="workflow-step">
            <span className="step-num">3</span>
            <span>Review & approve the article</span>
          </div>
          <div className="workflow-step">
            <span className="step-arrow">→</span>
          </div>
          <div className="workflow-step">
            <span className="step-num">4</span>
            <span>Article is searchable for users creating tickets</span>
          </div>
        </div>
      </div>

      {/* Summary */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem', marginBottom: '1.25rem' }}>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--primary)' }}>{articles.length}</div>
          <div className="stat-label">Total KB Articles</div>
          <div className="stat-detail">All articles in the system</div>
        </div>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--warning)' }}>{pendingCount}</div>
          <div className="stat-label">Pending Approval</div>
          <div className="stat-detail">Awaiting admin review</div>
        </div>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--success)' }}>{approvedCount}</div>
          <div className="stat-label">Approved & Live</div>
          <div className="stat-detail">Visible to users</div>
        </div>
        <div className="stat-card text-center">
          <div className="stat-value" style={{ color: 'var(--gray-600)' }}>
            {resolvedTickets.filter(t => !t.already_in_kb).length}
          </div>
          <div className="stat-label">Eligible Tickets</div>
          <div className="stat-detail">Resolved tickets not yet in KB</div>
        </div>
      </div>

      {error && <div className="alert alert-error" style={{ marginBottom: '1rem' }}>{error}</div>}
      {success && <div className="alert alert-success" style={{ marginBottom: '1rem' }}>{success}</div>}

      {/* Tab Bar */}
      <div className="filter-bar">
        <button className={`filter-btn ${tab === 'resolved' ? 'active' : ''}`} onClick={() => setTab('resolved')}>
          📋 Resolved Tickets ({resolvedTickets.filter(t => !t.already_in_kb).length} eligible)
        </button>
        <button className={`filter-btn ${tab === 'articles' ? 'active' : ''}`} onClick={() => setTab('articles')}>
          📚 KB Articles ({articles.length})
        </button>
      </div>

      {loading ? (
        <div className="loading">Loading…</div>
      ) : tab === 'resolved' ? (
        /* ── Resolved Tickets Tab ──────────────────────────────────────────── */
        <>
        <div className="info-tip">
          💡 <strong>Step 1 — Select source tickets:</strong> These are resolved tickets with
          summaries written by engineers. Click <strong>"Add to KB"</strong> to convert one
          into a knowledge base article. Tickets already in the KB are marked with a ✓ badge.
        </div>
        <div className="card">
          <div className="card-header">📋 Resolved Tickets — KB Candidates</div>
          {resolvedTickets.length === 0 ? (
            <div className="empty-state">
              <span style={{ fontSize: '2rem' }}>📭</span>
              <p><strong>No resolved tickets yet</strong></p>
              <p>Once engineers resolve tickets and add resolution summaries, they will appear here for KB conversion.</p>
            </div>
          ) : (
            <div className="table-container">
              <table>
                <thead>
                  <tr>
                    <th>Ticket ID</th>
                    <th>Title</th>
                    <th>Category</th>
                    <th>Resolved</th>
                    <th>Resolution Summary</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {resolvedTickets.map(t => (
                    <tr key={t.ticket_id}>
                      <td><code style={{ fontSize: '0.75rem' }}>{t.ticket_id}</code></td>
                      <td style={{ maxWidth: '180px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {t.title}
                      </td>
                      <td>{t.ml_category || <span style={{ color: 'var(--gray-400)' }}>—</span>}</td>
                      <td style={{ fontSize: '0.78rem', whiteSpace: 'nowrap' }}>{formatDate(t.resolved_at)}</td>
                      <td style={{ maxWidth: '250px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', fontSize: '0.82rem' }}>
                        {t.resolution_summary || '—'}
                      </td>
                      <td>
                        {t.already_in_kb ? (
                          <span className="badge badge-resolved" style={{ fontSize: '0.7rem' }}>✓ In KB</span>
                        ) : (
                          <button
                            className="btn btn-primary"
                            style={{ padding: '0.25rem 0.5rem', fontSize: '0.75rem' }}
                            onClick={() => openCreateModal(t)}
                          >
                            ➕ Add to KB
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
        </>
      ) : (
        /* ── KB Articles Tab ───────────────────────────────────────────────── */
        <>
          <div className="info-tip">
            💡 <strong>Step 2 — Manage articles:</strong> Review pending articles, approve them to
            make them searchable, or reject/edit them as needed. Only <strong>Approved</strong> articles
            appear in user search results.
          </div>

          {/* Article filter buttons */}
          <div className="filter-bar">
            {[
              { key: 'all' as ArticleFilter, label: `All (${articles.length})` },
              { key: 'PENDING' as ArticleFilter, label: `⏳ Pending (${pendingCount})` },
              { key: 'APPROVED' as ArticleFilter, label: `✓ Approved (${approvedCount})` },
              { key: 'REJECTED' as ArticleFilter, label: `✗ Rejected (${rejectedCount})` },
            ].map(f => (
              <button
                key={f.key}
                className={`filter-btn ${articleFilter === f.key ? 'active' : ''}`}
                onClick={() => setArticleFilter(f.key)}
              >
                {f.label}
              </button>
            ))}
          </div>

          <div className="card">
            <div className="card-header">📚 Knowledge Base Articles</div>
            {filteredArticles.length === 0 ? (
              <div className="empty-state">
                <span style={{ fontSize: '2rem' }}>📝</span>
                <p><strong>No articles match this filter</strong></p>
                <p>Try a different filter or create a new article from the Resolved Tickets tab.</p>
              </div>
            ) : (
              <div className="table-container">
                <table>
                  <thead>
                    <tr>
                      <th>KB ID</th>
                      <th>Title</th>
                      <th>Category</th>
                      <th>Source Ticket</th>
                      <th>Status</th>
                      <th>Created</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredArticles.map(a => (
                      <tr key={a.id}>
                        <td><code style={{ fontSize: '0.75rem' }}>{a.kb_id}</code></td>
                        <td style={{ maxWidth: '180px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {a.title}
                        </td>
                        <td>{a.category || <span style={{ color: 'var(--gray-400)' }}>—</span>}</td>
                        <td><code style={{ fontSize: '0.7rem' }}>{a.source_ticket_id || '—'}</code></td>
                        <td>{statusBadge(a.status)}</td>
                        <td style={{ fontSize: '0.78rem', whiteSpace: 'nowrap' }}>{formatDate(a.created_at)}</td>
                        <td>
                          <div className="flex gap-1">
                            {a.status === 'PENDING' && (
                              <>
                                <button
                                  className="btn btn-primary"
                                  style={{ padding: '0.2rem 0.4rem', fontSize: '0.7rem' }}
                                  onClick={() => approveArticle(a.id)}
                                >
                                  ✓ Approve
                                </button>
                                <button
                                  className="btn btn-secondary"
                                  style={{ padding: '0.2rem 0.4rem', fontSize: '0.7rem' }}
                                  onClick={() => rejectArticle(a.id)}
                                >
                                  ✗ Reject
                                </button>
                              </>
                            )}
                            <button
                              className="btn btn-secondary"
                              style={{ padding: '0.2rem 0.4rem', fontSize: '0.7rem' }}
                              onClick={() => openEditModal(a)}
                            >
                              ✏ Edit
                            </button>
                            <button
                              className="btn btn-secondary"
                              style={{ padding: '0.2rem 0.4rem', fontSize: '0.7rem', color: 'var(--danger)' }}
                              onClick={() => deleteArticle(a.id, a.kb_id)}
                            >
                              🗑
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
        </>
      )}

      {/* ── Create KB Article Modal ────────────────────────────────────────── */}
      {createModal && (
        <div className="modal-overlay" onClick={() => setCreateModal(null)}>
          <div className="modal-content" style={{ width: '600px' }} onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h3>➕ Add to Knowledge Base</h3>
              <p style={{ margin: 0, fontSize: '0.82rem', color: 'var(--gray-500)' }}>
                Creating article from ticket <strong>{createModal.ticket.ticket_id}</strong>.
                Review the pre-filled content below and edit as needed.
              </p>
            </div>
            <div style={{ display: 'grid', gap: '1rem', padding: '1rem 0' }}>
              <div>
                <label className="form-label">Title *</label>
                <input
                  className="form-input"
                  value={createModal.title}
                  onChange={e => setCreateModal(prev => prev ? { ...prev, title: e.target.value } : null)}
                />
              </div>
              <div>
                <label className="form-label">Problem Description</label>
                <textarea
                  className="form-input"
                  rows={4}
                  placeholder="Describe the problem this article addresses…"
                  value={createModal.problem}
                  onChange={e => setCreateModal(prev => prev ? { ...prev, problem: e.target.value } : null)}
                />
              </div>
              <div>
                <label className="form-label">Resolution *</label>
                <textarea
                  className="form-input"
                  rows={4}
                  placeholder="Step-by-step resolution or solution…"
                  value={createModal.resolution}
                  onChange={e => setCreateModal(prev => prev ? { ...prev, resolution: e.target.value } : null)}
                />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                <div>
                  <label className="form-label">Category</label>
                  <input
                    className="form-input"
                    value={createModal.category}
                    placeholder="e.g. Network Issue"
                    onChange={e => setCreateModal(prev => prev ? { ...prev, category: e.target.value } : null)}
                  />
                </div>
                <div>
                  <label className="form-label">Tags (comma-separated)</label>
                  <input
                    className="form-input"
                    value={createModal.tags}
                    placeholder="e.g. network, vpn, dns"
                    onChange={e => setCreateModal(prev => prev ? { ...prev, tags: e.target.value } : null)}
                  />
                </div>
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-secondary" onClick={() => setCreateModal(null)} disabled={createModal.submitting}>
                Cancel
              </button>
              <button className="btn btn-primary" onClick={submitCreate} disabled={createModal.submitting || !createModal.title || !createModal.resolution}>
                {createModal.submitting ? 'Creating…' : '✓ Create KB Article'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── Edit KB Article Modal ──────────────────────────────────────────── */}
      {editModal && (
        <div className="modal-overlay" onClick={() => setEditModal(null)}>
          <div className="modal-content" style={{ width: '600px' }} onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h3>✏ Edit KB Article</h3>
              <p style={{ margin: 0, fontSize: '0.82rem', color: 'var(--gray-500)' }}>
                Editing <strong>{editModal.article.kb_id}</strong>. Changes are saved immediately.
              </p>
            </div>
            <div style={{ display: 'grid', gap: '1rem', padding: '1rem 0' }}>
              <div>
                <label className="form-label">Title</label>
                <input
                  className="form-input"
                  value={editModal.title}
                  onChange={e => setEditModal(prev => prev ? { ...prev, title: e.target.value } : null)}
                />
              </div>
              <div>
                <label className="form-label">Problem Description</label>
                <textarea
                  className="form-input"
                  rows={4}
                  value={editModal.problem}
                  onChange={e => setEditModal(prev => prev ? { ...prev, problem: e.target.value } : null)}
                />
              </div>
              <div>
                <label className="form-label">Resolution</label>
                <textarea
                  className="form-input"
                  rows={4}
                  value={editModal.resolution}
                  onChange={e => setEditModal(prev => prev ? { ...prev, resolution: e.target.value } : null)}
                />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                <div>
                  <label className="form-label">Category</label>
                  <input
                    className="form-input"
                    value={editModal.category}
                    onChange={e => setEditModal(prev => prev ? { ...prev, category: e.target.value } : null)}
                  />
                </div>
                <div>
                  <label className="form-label">Tags (comma-separated)</label>
                  <input
                    className="form-input"
                    value={editModal.tags}
                    onChange={e => setEditModal(prev => prev ? { ...prev, tags: e.target.value } : null)}
                  />
                </div>
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-secondary" onClick={() => setEditModal(null)} disabled={editModal.submitting}>
                Cancel
              </button>
              <button className="btn btn-primary" onClick={submitEdit} disabled={editModal.submitting}>
                {editModal.submitting ? 'Saving…' : '✓ Save Changes'}
              </button>
            </div>
          </div>
        </div>
      )}
    </Layout>
  )
}
