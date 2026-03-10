import { useState, useEffect, useRef } from 'react'
import { useParams, Link } from 'react-router-dom'
import Layout from '../../components/Layout'
import { ticketService, Ticket, TicketComment, KBArticle } from '../../services/ticket.service'
import { adminService } from '../../services/admin.service'

export default function EngineerTicketDetail() {
  const { ticketId } = useParams<{ ticketId: string }>()
  const [ticket, setTicket] = useState<Ticket | null>(null)
  const [confidenceThreshold, setConfidenceThreshold] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [updating, setUpdating] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [showResolveModal, setShowResolveModal] = useState(false)
  const [resolutionSummary, setResolutionSummary] = useState('')

  // Comments state
  const [comments, setComments] = useState<TicketComment[]>([])
  const [newComment, setNewComment] = useState('')
  const [commentFile, setCommentFile] = useState<File | null>(null)
  const [isInternal, setIsInternal] = useState(false)
  const [sendingComment, setSendingComment] = useState(false)
  const [commentError, setCommentError] = useState('')
  const fileInputRef = useRef<HTMLInputElement>(null)

  // AI Assistance state
  const [kbArticles, setKbArticles] = useState<KBArticle[]>([])
  const [kbSummary, setKbSummary] = useState('')
  const [kbLoading, setKbLoading] = useState(false)
  const [kbLoaded, setKbLoaded] = useState(false)
  const [, setTick] = useState(0) // forces re-render for live SLA countdown

  // Live SLA countdown — re-render every 30 seconds
  useEffect(() => {
    const timer = setInterval(() => setTick(t => t + 1), 30000)
    return () => clearInterval(timer)
  }, [])

  // Auto-refresh comments every 15 seconds
  useEffect(() => {
    if (!ticketId) return
    const interval = setInterval(async () => {
      try {
        const commentsData = await ticketService.getComments(ticketId)
        setComments(commentsData)
      } catch { /* ignore */ }
    }, 15000)
    return () => clearInterval(interval)
  }, [ticketId])
  
  useEffect(() => {
    if (ticketId) {
      loadAll()
    }
  }, [ticketId])
  
  const loadAll = async () => {
    try {
      const [data, cfg] = await Promise.all([
        ticketService.getTicket(ticketId!),
        adminService.getPublicConfig(),
      ])
      setTicket(data)
      setConfidenceThreshold(cfg.ml_confidence_threshold)

      // Load comments
      try {
        const commentsData = await ticketService.getComments(ticketId!)
        setComments(commentsData)
      } catch {
        // Comments may not exist yet
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load ticket')
    } finally {
      setLoading(false)
    }
  }

  const handleSendComment = async () => {
    if (!newComment.trim() && !commentFile) return
    setSendingComment(true)
    setCommentError('')
    try {
      let comment: TicketComment
      if (commentFile) {
        comment = await ticketService.addCommentWithAttachment(
          ticketId!,
          newComment || `Attached file: ${commentFile.name}`,
          commentFile,
          isInternal,
        )
      } else {
        comment = await ticketService.addComment(ticketId!, newComment, isInternal)
      }
      setComments(prev => [...prev, comment])
      setNewComment('')
      setCommentFile(null)
      setIsInternal(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    } catch (err: any) {
      setCommentError(err.response?.data?.detail || 'Failed to send comment')
    } finally {
      setSendingComment(false)
    }
  }
  
  const updateStatus = async (newStatus: string, resolutionText?: string) => {
    setUpdating(true)
    setError('')
    setSuccess('')
    try {
      const updated = await ticketService.updateTicketStatus(ticketId!, newStatus, resolutionText)
      setTicket(updated)
      setSuccess(`Status updated to ${newStatus}`)
      setShowResolveModal(false)
      setResolutionSummary('')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to update status')
    } finally {
      setUpdating(false)
    }
  }

  const handleResolve = () => {
    if (!resolutionSummary.trim()) {
      setError('Resolution summary is required')
      return
    }
    updateStatus('RESOLVED', resolutionSummary)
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
    return new Date(dateStr).toLocaleString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  }

  const formatTimeRemaining = (dueStr: string) => {
    const now = Date.now()
    const due = new Date(dueStr).getTime()
    const diff = due - now
    const absDiff = Math.abs(diff)
    const mins = Math.floor(absDiff / 60000)
    const hrs = Math.floor(mins / 60)
    const remainMins = mins % 60
    const days = Math.floor(hrs / 24)
    const remainHrs = hrs % 24
    const overdue = diff < 0
    let timeStr = ''
    if (days > 0) timeStr = `${days}d ${remainHrs}h`
    else if (hrs > 0) timeStr = `${hrs}h ${remainMins}m`
    else timeStr = `${mins}m`
    return { timeStr, overdue, minutesLeft: diff / 60000 }
  }

  const getSlaRowStyle = (breached: boolean | undefined, dueStr: string | undefined) => {
    if (breached) return { bg: '#fef2f2', border: '#dc2626', text: '#991b1b' }
    if (!dueStr) return { bg: '#f9fafb', border: '#d1d5db', text: '#374151' }
    const { minutesLeft } = formatTimeRemaining(dueStr)
    if (minutesLeft <= 0) return { bg: '#fef2f2', border: '#dc2626', text: '#991b1b' }
    if (minutesLeft < 30) return { bg: '#fffbeb', border: '#f59e0b', text: '#92400e' }
    if (minutesLeft < 120) return { bg: '#eff6ff', border: '#3b82f6', text: '#1e40af' }
    return { bg: '#f0fdf4', border: '#22c55e', text: '#166534' }
  }
  
  if (loading) {
    return (
      <Layout title="Ticket Details">
        <div className="loading">Loading...</div>
      </Layout>
    )
  }
  
  if (error && !ticket) {
    return (
      <Layout title="Ticket Details">
        <div className="alert alert-error">{error}</div>
        <Link to="/engineer" className="btn btn-secondary">Back to Dashboard</Link>
      </Layout>
    )
  }
  
  if (!ticket) return null
  
  return (
    <Layout title={`Ticket: ${ticket.ticket_id}`}>
      <Link to="/engineer" className="btn btn-secondary mb-2">← Back to Dashboard</Link>
      
      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}
      
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '1.5rem' }}>
        {/* Main content */}
        <div>
          <div className="card">
            <div className="flex justify-between items-center mb-2">
              <h3>{ticket.title}</h3>
              <span className={`badge ${getStatusBadge(ticket.status || 'OPEN')}`}>
                {(ticket.status || 'OPEN').replace('_', ' ')}
              </span>
            </div>
            
            <div style={{ marginBottom: '1rem' }}>
              {ticket.ml_priority && (
                <span className={`badge badge-${ticket.ml_priority.toLowerCase()}`} style={{ marginRight: '0.5rem' }}>
                  {ticket.ml_priority}
                </span>
              )}
              {ticket.ml_category && (
                <span className="badge badge-open" style={{ marginRight: '0.5rem' }}>{ticket.ml_category}</span>
              )}
              {ticket.requires_admin_review ? (
                <span className="badge badge-review">⚠ Review Needed</span>
              ) : (
                <span className="badge badge-auto">✓ Auto-Assigned</span>
              )}
            </div>
            
            <div className="card" style={{ background: 'var(--gray-50)' }}>
              <strong>Description:</strong>
              <p style={{ marginTop: '0.5rem', whiteSpace: 'pre-wrap' }}>{ticket.description}</p>
            </div>
          </div>
          
          {/* ML Classification Info */}
          {ticket.ml_final_confidence && (
            <div className="card">
              <div className="card-header">🤖 ML Classification</div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                <div>
                  <strong>Category:</strong><br/>
                  <span className="badge badge-open">{ticket.ml_category}</span>
                </div>
                <div>
                  <strong>Review Status:</strong><br/>
                  {ticket.requires_admin_review ? (
                    <span className="badge badge-review">⚠ Low Confidence</span>
                  ) : (
                    <span className="badge badge-auto">✓ High Confidence</span>
                  )}
                </div>
              </div>
              
              {confidenceThreshold !== null && (
              <div style={{ marginTop: '1rem' }}>
                <strong>Confidence Score:</strong>
                <div className="confidence-bar" style={{ marginTop: '0.5rem' }}>
                  <div 
                    className={`confidence-fill ${ticket.ml_final_confidence < confidenceThreshold ? 'low' : ticket.ml_final_confidence < 0.6 ? 'medium' : 'high'}`}
                    style={{ width: `${ticket.ml_final_confidence * 100}%` }}
                  ></div>
                </div>
                <div className="flex justify-between" style={{ fontSize: '0.75rem', color: 'var(--gray-500)', marginTop: '0.25rem' }}>
                  <span>{(ticket.ml_final_confidence * 100).toFixed(1)}%</span>
                  <span>Threshold: {(confidenceThreshold * 100).toFixed(0)}%</span>
                </div>
              </div>
              )}
            </div>
          )}

          {/* Resolution Summary - shown when resolved */}
          {ticket.resolution_summary && (ticket.status === 'RESOLVED' || ticket.status === 'CLOSED') && (
            <div className="card" style={{ borderLeft: '4px solid var(--success)' }}>
              <div className="card-header">✅ Resolution Summary</div>
              <p style={{ whiteSpace: 'pre-wrap', color: 'var(--gray-700)' }}>{ticket.resolution_summary}</p>
            </div>
          )}
        </div>
        
        {/* Sidebar */}
        <div>
          <div className="card">
            <div className="card-header">📋 Details</div>
            <div style={{ fontSize: '0.875rem' }}>
              <div style={{ marginBottom: '0.75rem' }}>
                <strong>Ticket ID:</strong><br/>
                <code>{ticket.ticket_id}</code>
              </div>
              <div style={{ marginBottom: '0.75rem' }}>
                <strong>Created:</strong><br/>
                {formatDate(ticket.created_at)}
              </div>
              <div style={{ marginBottom: '0.75rem' }}>
                <strong>Updated:</strong><br/>
                {formatDate(ticket.updated_at)}
              </div>
            </div>
          </div>
          
          {/* SLA Indicators */}
          {ticket.sla_response_due_at && (() => {
            const isClosed = ticket.status === 'RESOLVED' || ticket.status === 'CLOSED'

            // --- RESOLVED / CLOSED: show final SLA outcome ---
            if (isClosed) {
              const anyBreach = ticket.sla_response_breached || ticket.sla_resolution_breached
              return (
                <div className="card">
                  <div className="card-header">{anyBreach ? '❌' : '✅'} SLA Result</div>
                  <div style={{ fontSize: '0.85rem' }}>
                    {/* Response SLA outcome */}
                    <div style={{
                      padding: '0.6rem 0.75rem', borderRadius: '8px', marginBottom: '0.6rem',
                      background: ticket.sla_response_breached ? '#fef2f2' : '#f0fdf4',
                      borderLeft: `3px solid ${ticket.sla_response_breached ? '#dc2626' : '#22c55e'}`,
                    }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <span style={{ fontSize: '1.1rem' }}>{ticket.sla_response_breached ? '❌' : '✅'}</span>
                        <div>
                          <div style={{ fontWeight: 600, color: ticket.sla_response_breached ? '#dc2626' : '#166534' }}>
                            First Response — {ticket.sla_response_breached ? 'Missed' : 'Met'}
                          </div>
                          <div style={{ fontSize: '0.7rem', color: 'var(--gray-500)' }}>
                            Deadline was: {formatDate(ticket.sla_response_due_at!)}
                          </div>
                        </div>
                      </div>
                    </div>
                    {/* Resolution SLA outcome */}
                    <div style={{
                      padding: '0.6rem 0.75rem', borderRadius: '8px',
                      background: ticket.sla_resolution_breached ? '#fef2f2' : '#f0fdf4',
                      borderLeft: `3px solid ${ticket.sla_resolution_breached ? '#dc2626' : '#22c55e'}`,
                    }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <span style={{ fontSize: '1.1rem' }}>{ticket.sla_resolution_breached ? '❌' : '✅'}</span>
                        <div>
                          <div style={{ fontWeight: 600, color: ticket.sla_resolution_breached ? '#dc2626' : '#166534' }}>
                            Full Resolution — {ticket.sla_resolution_breached ? 'Missed' : 'Met'}
                          </div>
                          <div style={{ fontSize: '0.7rem', color: 'var(--gray-500)' }}>
                            {ticket.sla_resolution_due_at
                              ? `Deadline was: ${formatDate(ticket.sla_resolution_due_at)}`
                              : 'No deadline was set'}
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )
            }

            // --- ACTIVE ticket: show live countdown ---
            return (
              <div className="card">
                <div className="card-header">⏱ SLA Deadlines</div>
                <div style={{ fontSize: '0.85rem' }}>
                  {/* Response SLA */}
                  {(() => {
                    const style = getSlaRowStyle(ticket.sla_response_breached, ticket.sla_response_due_at)
                    const tr = ticket.sla_response_due_at ? formatTimeRemaining(ticket.sla_response_due_at) : null
                    return (
                      <div style={{ padding: '0.6rem 0.75rem', borderRadius: '8px', background: style.bg, borderLeft: `3px solid ${style.border}`, marginBottom: '0.6rem' }}>
                        <div style={{ fontWeight: 600, color: style.text, marginBottom: '0.25rem' }}>
                          First Response
                        </div>
                        <div style={{ color: 'var(--gray-500)', fontSize: '0.7rem', marginBottom: '0.35rem' }}>
                          How quickly you should reply to the user
                        </div>
                        {ticket.sla_response_breached ? (
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                            <span style={{ fontSize: '1.1rem' }}>🚨</span>
                            <div>
                              <div style={{ color: '#dc2626', fontWeight: 600 }}>Overdue{tr ? ` by ${tr.timeStr}` : ''}</div>
                              <div style={{ fontSize: '0.7rem', color: '#991b1b' }}>Respond to the user immediately</div>
                            </div>
                          </div>
                        ) : tr ? (
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                            <span style={{ fontSize: '1.1rem' }}>{tr.minutesLeft < 30 ? '⏳' : tr.minutesLeft < 120 ? '🕐' : '✅'}</span>
                            <div>
                              <div style={{ color: style.text, fontWeight: 600 }}>{tr.timeStr} remaining</div>
                              <div style={{ fontSize: '0.7rem', color: 'var(--gray-500)' }}>Due: {formatDate(ticket.sla_response_due_at!)}</div>
                            </div>
                          </div>
                        ) : null}
                      </div>
                    )
                  })()}

                  {/* Resolution SLA */}
                  {(() => {
                    const style = getSlaRowStyle(ticket.sla_resolution_breached, ticket.sla_resolution_due_at)
                    const tr = ticket.sla_resolution_due_at ? formatTimeRemaining(ticket.sla_resolution_due_at) : null
                    return (
                      <div style={{ padding: '0.6rem 0.75rem', borderRadius: '8px', background: style.bg, borderLeft: `3px solid ${style.border}` }}>
                        <div style={{ fontWeight: 600, color: style.text, marginBottom: '0.25rem' }}>
                          Full Resolution
                        </div>
                        <div style={{ color: 'var(--gray-500)', fontSize: '0.7rem', marginBottom: '0.35rem' }}>
                          Deadline to fully resolve this ticket
                        </div>
                        {ticket.sla_resolution_breached ? (
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                            <span style={{ fontSize: '1.1rem' }}>🚨</span>
                            <div>
                              <div style={{ color: '#dc2626', fontWeight: 600 }}>Overdue{tr ? ` by ${tr.timeStr}` : ''}</div>
                              <div style={{ fontSize: '0.7rem', color: '#991b1b' }}>Ticket has been escalated</div>
                            </div>
                          </div>
                        ) : tr ? (
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                            <span style={{ fontSize: '1.1rem' }}>{tr.minutesLeft < 30 ? '⏳' : tr.minutesLeft < 120 ? '🕐' : '✅'}</span>
                            <div>
                              <div style={{ color: style.text, fontWeight: 600 }}>{tr.timeStr} remaining</div>
                              <div style={{ fontSize: '0.7rem', color: 'var(--gray-500)' }}>Due: {formatDate(ticket.sla_resolution_due_at!)}</div>
                            </div>
                          </div>
                        ) : (
                          <div style={{ color: 'var(--gray-500)' }}>No deadline set</div>
                        )}
                      </div>
                    )
                  })()}
                </div>
              </div>
            )
          })()}

          <div className="card">
            <div className="card-header">⚡ Actions</div>
            <div className="flex flex-column gap-1" style={{ flexDirection: 'column' }}>
              {ticket.status === 'OPEN' && (
                <button 
                  className="btn btn-primary" 
                  onClick={() => updateStatus('IN_PROGRESS')}
                  disabled={updating}
                  style={{ width: '100%' }}
                >
                  Start Working
                </button>
              )}
              {ticket.status === 'IN_PROGRESS' && (
                <>
                  <button 
                    className="btn btn-warning" 
                    onClick={() => updateStatus('WAITING')}
                    disabled={updating}
                    style={{ width: '100%', background: 'var(--warning)', color: 'white' }}
                  >
                    Waiting on User
                  </button>
                  <button 
                    className="btn btn-success" 
                    onClick={() => setShowResolveModal(true)}
                    disabled={updating}
                    style={{ width: '100%' }}
                  >
                    Mark Resolved
                  </button>
                </>
              )}
              {ticket.status === 'WAITING' && (
                <button 
                  className="btn btn-primary" 
                  onClick={() => updateStatus('IN_PROGRESS')}
                  disabled={updating}
                  style={{ width: '100%' }}
                >
                  Resume Working
                </button>
              )}
              {ticket.status === 'RESOLVED' && (
                <button 
                  className="btn btn-secondary" 
                  onClick={() => updateStatus('CLOSED')}
                  disabled={updating}
                  style={{ width: '100%' }}
                >
                  Close Ticket
                </button>
              )}
            </div>
          </div>

          {/* AI Assistance Panel */}
          {ticket.status !== 'CLOSED' && ticket.status !== 'RESOLVED' && (
            <div className="card">
              <div className="card-header">🤖 AI Assistance</div>
              {!kbLoaded ? (
                <button
                  className="btn btn-primary"
                  style={{ width: '100%' }}
                  onClick={async () => {
                    setKbLoading(true)
                    try {
                      const res = await ticketService.getKBSuggestions(ticketId!)
                      setKbArticles(res.kb_articles)
                      setKbSummary(res.summary || '')
                      setKbLoaded(true)
                    } catch { /* ignore */ }
                    setKbLoading(false)
                  }}
                  disabled={kbLoading}
                >
                  {kbLoading ? 'Searching...' : '🔍 Find Similar KB Articles'}
                </button>
              ) : (
                <div>
                  {kbSummary && (
                    <div style={{ background: 'var(--gray-50)', padding: '0.75rem', borderRadius: '0.375rem', marginBottom: '0.75rem', fontSize: '0.85rem' }}>
                      <strong>📝 AI Summary:</strong>
                      <p style={{ margin: '0.25rem 0 0', whiteSpace: 'pre-line', color: 'var(--gray-700)' }}>{kbSummary}</p>
                    </div>
                  )}
                  {kbArticles.length === 0 ? (
                    <p style={{ color: 'var(--gray-500)', fontSize: '0.85rem' }}>No relevant KB articles found.</p>
                  ) : (
                    kbArticles.map((article, idx) => (
                      <div key={idx} style={{ padding: '0.5rem', marginBottom: '0.5rem', borderLeft: '3px solid var(--primary)', background: 'var(--gray-50)', borderRadius: '0.25rem', fontSize: '0.8rem' }}>
                        <div style={{ fontWeight: 600, marginBottom: '0.25rem' }}>{article.title}</div>
                        <div style={{ color: 'var(--gray-600)' }}>
                          <strong>Fix:</strong> {(article.resolution || '').substring(0, 150)}{(article.resolution || '').length > 150 ? '...' : ''}
                        </div>
                        <div style={{ marginTop: '0.25rem' }}>
                          <span className="badge badge-open" style={{ fontSize: '0.65rem' }}>{article.metadata?.category || 'General'}</span>
                          <span style={{ color: 'var(--gray-400)', marginLeft: '0.5rem', fontSize: '0.7rem' }}>{(article.similarity_score * 100).toFixed(0)}% match</span>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Comments Section */}
      <div className="card" style={{ marginTop: '1.5rem' }}>
        <div className="card-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span>💬 Comments & Communication</span>
          <button
            className="btn btn-secondary"
            style={{ fontSize: '0.75rem', padding: '0.25rem 0.75rem' }}
            onClick={async () => {
              try {
                const data = await ticketService.getComments(ticketId!)
                setComments(data)
              } catch { /* ignore */ }
            }}
          >
            🔄 Refresh
          </button>
        </div>

        {comments.length === 0 ? (
          <p style={{ color: 'var(--gray-500)', padding: '1rem 0' }}>No comments yet. Start the conversation below.</p>
        ) : (
          <div style={{ maxHeight: '400px', overflowY: 'auto', marginBottom: '1rem' }}>
            {comments.map((c) => (
              <div
                key={c.id}
                style={{
                  padding: '0.75rem',
                  marginBottom: '0.5rem',
                  borderRadius: '0.5rem',
                  background: c.is_internal
                    ? 'var(--warning-light, #fef3c7)'
                    : c.user_role === 'ENGINEER'
                    ? 'var(--primary-light, #e0f2fe)'
                    : 'var(--gray-50, #f9fafb)',
                  borderLeft: c.is_internal
                    ? '3px solid var(--warning, #f59e0b)'
                    : c.user_role === 'ENGINEER'
                    ? '3px solid var(--primary)'
                    : '3px solid var(--gray-300)',
                }}
              >
                <div className="flex justify-between" style={{ fontSize: '0.75rem', marginBottom: '0.25rem' }}>
                  <strong>
                    {c.user_name}
                    <span className="badge" style={{ marginLeft: '0.5rem', fontSize: '0.65rem' }}>
                      {c.user_role === 'ENGINEER' ? '🔧 You' : c.user_role === 'USER' ? '👤 User' : c.user_role}
                    </span>
                    {c.is_internal && (
                      <span className="badge badge-warning" style={{ marginLeft: '0.25rem', fontSize: '0.65rem' }}>🔒 Internal</span>
                    )}
                  </strong>
                  <span style={{ color: 'var(--gray-500)' }}>{formatDate(c.created_at)}</span>
                </div>
                <p style={{ margin: '0.25rem 0', whiteSpace: 'pre-wrap' }}>{c.content}</p>
                {c.attachment_filename && (
                  <button
                    onClick={() => ticketService.downloadAttachment(c.attachment_path || '', c.attachment_filename || '')}
                    style={{ fontSize: '0.8rem', color: 'var(--primary)', background: 'none', border: 'none', cursor: 'pointer', padding: 0, textDecoration: 'underline' }}
                  >
                    📎 {c.attachment_filename}
                  </button>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Comment Input */}
        {ticket.status !== 'CLOSED' && (
          <div style={{ borderTop: '1px solid var(--gray-200)', paddingTop: '1rem' }}>
            {commentError && <div className="alert alert-error" style={{ marginBottom: '0.5rem' }}>{commentError}</div>}
            <textarea
              value={newComment}
              onChange={(e) => setNewComment(e.target.value)}
              placeholder="Type your reply to the user..."
              style={{
                width: '100%',
                minHeight: '80px',
                padding: '0.75rem',
                border: '1px solid var(--gray-300)',
                borderRadius: '0.375rem',
                marginBottom: '0.5rem',
                resize: 'vertical',
              }}
            />
            <div className="flex justify-between items-center">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                <input
                  type="file"
                  ref={fileInputRef}
                  onChange={(e) => setCommentFile(e.target.files?.[0] || null)}
                  style={{ display: 'none' }}
                />
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => fileInputRef.current?.click()}
                  style={{ fontSize: '0.85rem' }}
                >
                  📎 Attach
                </button>
                {commentFile && (
                  <span style={{ fontSize: '0.8rem', color: 'var(--gray-600)' }}>
                    {commentFile.name}
                    <button
                      type="button"
                      onClick={() => { setCommentFile(null); if (fileInputRef.current) fileInputRef.current.value = '' }}
                      style={{ marginLeft: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', color: 'var(--danger)' }}
                    >✕</button>
                  </span>
                )}
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', fontSize: '0.8rem', cursor: 'pointer', color: 'var(--gray-600)' }}>
                  <input
                    type="checkbox"
                    checked={isInternal}
                    onChange={(e) => setIsInternal(e.target.checked)}
                  />
                  🔒 Internal Note
                </label>
              </div>
              <button
                className="btn btn-primary"
                onClick={handleSendComment}
                disabled={sendingComment || (!newComment.trim() && !commentFile)}
              >
                {sendingComment ? 'Sending...' : 'Send'}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Resolution Summary Modal */}
      {showResolveModal && (
        <div style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: 'rgba(0, 0, 0, 0.5)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 1000
        }}>
          <div className="card" style={{
            width: '100%',
            maxWidth: '500px',
            padding: '1.5rem'
          }}>
            <h3 style={{ marginBottom: '1rem' }}>✅ Resolve Ticket</h3>
            <p style={{ color: 'var(--gray-600)', marginBottom: '1rem' }}>
              Please provide a summary of how this ticket was resolved:
            </p>
            <textarea
              value={resolutionSummary}
              onChange={(e) => setResolutionSummary(e.target.value)}
              placeholder="Enter resolution summary..."
              style={{
                width: '100%',
                minHeight: '120px',
                padding: '0.75rem',
                border: '1px solid var(--gray-300)',
                borderRadius: '0.375rem',
                marginBottom: '1rem',
                resize: 'vertical'
              }}
            />
            {error && <div className="alert alert-error" style={{ marginBottom: '1rem' }}>{error}</div>}
            <div className="flex gap-1" style={{ justifyContent: 'flex-end' }}>
              <button
                className="btn btn-secondary"
                onClick={() => {
                  setShowResolveModal(false)
                  setResolutionSummary('')
                  setError('')
                }}
                disabled={updating}
              >
                Cancel
              </button>
              <button
                className="btn btn-success"
                onClick={handleResolve}
                disabled={updating || !resolutionSummary.trim()}
              >
                {updating ? 'Saving...' : 'Confirm Resolution'}
              </button>
            </div>
          </div>
        </div>
      )}
    </Layout>
  )
}
