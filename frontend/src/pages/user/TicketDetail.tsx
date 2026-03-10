import { useState, useEffect, useRef } from 'react'
import { useParams, Link } from 'react-router-dom'
import Layout from '../../components/Layout'
import { ticketService, Ticket, TicketComment } from '../../services/ticket.service'

const STATUS_ORDER = ['OPEN', 'IN_PROGRESS', 'RESOLVED', 'CLOSED']

export default function TicketDetail() {
  const { ticketId } = useParams<{ ticketId: string }>()
  const [ticket, setTicket] = useState<Ticket | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // Comments state
  const [comments, setComments] = useState<TicketComment[]>([])
  const [newComment, setNewComment] = useState('')
  const [commentFile, setCommentFile] = useState<File | null>(null)
  const [sendingComment, setSendingComment] = useState(false)
  const [commentError, setCommentError] = useState('')
  const fileInputRef = useRef<HTMLInputElement>(null)
  const commentsEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (ticketId) loadAll()
  }, [ticketId])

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

  const loadAll = async () => {
    try {
      const data = await ticketService.getTicket(ticketId!)
      setTicket(data)
      try {
        const commentsData = await ticketService.getComments(ticketId!)
        setComments(commentsData)
      } catch { /* no comments yet */ }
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
          ticketId!, newComment || `Attached file: ${commentFile.name}`, commentFile
        )
      } else {
        comment = await ticketService.addComment(ticketId!, newComment)
      }
      setComments(prev => [...prev, comment])
      setNewComment('')
      setCommentFile(null)
      if (fileInputRef.current) fileInputRef.current.value = ''
      setTimeout(() => commentsEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 100)
    } catch (err: any) {
      setCommentError(err.response?.data?.detail || 'Failed to send comment')
    } finally {
      setSendingComment(false)
    }
  }

  /* helpers */
  const getStatusBadge = (status: string) => {
    const badges: Record<string, string> = {
      OPEN: 'badge-open', IN_PROGRESS: 'badge-in-progress',
      WAITING: 'badge-waiting', RESOLVED: 'badge-resolved', CLOSED: 'badge-closed',
    }
    return badges[status] || 'badge-open'
  }

  const formatDate = (dateStr: string) =>
    new Date(dateStr).toLocaleString('en-US', {
      month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit',
    })

  const formatShortDate = (dateStr: string) =>
    new Date(dateStr).toLocaleString('en-US', {
      month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
    })

  const getInitials = (name: string) => {
    const parts = name.split(' ')
    return parts.length > 1
      ? (parts[0][0] + parts[parts.length - 1][0]).toUpperCase()
      : name.substring(0, 2).toUpperCase()
  }

  const statusReached = (targetStatus: string) => {
    if (!ticket) return false
    const currentIdx = STATUS_ORDER.indexOf(ticket.status || 'OPEN')
    const targetIdx = STATUS_ORDER.indexOf(targetStatus)
    return currentIdx >= targetIdx
  }

  /* ---------- render ---------- */
  if (loading) {
    return <Layout title="Ticket Details"><div className="loading">Loading...</div></Layout>
  }
  if (error || !ticket) {
    return (
      <Layout title="Ticket Details">
        <div className="alert alert-error">{error || 'Ticket not found'}</div>
        <Link to="/user" className="btn btn-secondary">Back to My Tickets</Link>
      </Layout>
    )
  }

  return (
    <Layout title={`Ticket: ${ticket.ticket_id}`}>
      {/* back link */}
      <Link to="/user" className="user-detail-back">← Back to My Tickets</Link>

      {/* main card */}
      <div className="user-detail-card">
        {/* header row */}
        <div className="user-detail-header">
          <div className="user-detail-title-group">
            <div className="user-detail-title">{ticket.title}</div>
            <div className="user-detail-badges">
              <span className={`badge ${getStatusBadge(ticket.status || 'OPEN')}`}>
                {(ticket.status || 'OPEN').replace('_', ' ')}
              </span>
              {ticket.ml_priority && (
                <span className={`badge badge-${ticket.ml_priority.toLowerCase()}`}>
                  {ticket.ml_priority}
                </span>
              )}
              {ticket.requires_admin_review && (
                <span className="badge badge-review">⚠ Pending Review</span>
              )}
            </div>
          </div>
        </div>

        {/* status progress */}
        <div className="user-status-progress">
          {STATUS_ORDER.map((s, i) => (
            <div key={s} style={{ display: 'contents' }}>
              <div className={`user-status-step ${statusReached(s) ? (ticket.status === s ? 'current' : 'reached') : ''}`}>
                <div className="user-status-dot" />
                <span className="user-status-step-label">{s.replace('_', ' ')}</span>
              </div>
              {i < STATUS_ORDER.length - 1 && (
                <div className={`user-status-line ${statusReached(STATUS_ORDER[i + 1]) ? 'filled' : ''}`} />
              )}
            </div>
          ))}
        </div>

        {/* description */}
        <div className="user-detail-desc">
          <div className="user-detail-desc-label">Description</div>
          <p>{ticket.description}</p>
        </div>

        {/* metadata */}
        <div className="user-detail-meta">
          <div className="user-detail-meta-item">
            <span className="user-detail-meta-label">Created</span>
            <span className="user-detail-meta-value">{formatDate(ticket.created_at)}</span>
          </div>
          <div className="user-detail-meta-item">
            <span className="user-detail-meta-label">Last Updated</span>
            <span className="user-detail-meta-value">{formatDate(ticket.updated_at)}</span>
          </div>
          {ticket.ml_category && (
            <div className="user-detail-meta-item">
              <span className="user-detail-meta-label">Category</span>
              <span className="user-detail-meta-value">
                <span className="badge badge-open">{ticket.ml_category}</span>
              </span>
            </div>
          )}
          {ticket.assigned_engineer_name && (
            <div className="user-detail-meta-item">
              <span className="user-detail-meta-label">Assigned Engineer</span>
              <span className="user-detail-meta-value">🔧 {ticket.assigned_engineer_name}</span>
            </div>
          )}
        </div>
      </div>

      {/* ───── Comments ───── */}
      <div className="user-comments-card">
        <div className="user-comments-header">
          <span className="user-comments-title">
            💬 Comments
            <span className="user-comments-count">{comments.length}</span>
          </span>
          <button
            className="user-comments-refresh"
            onClick={async () => {
              try { const data = await ticketService.getComments(ticketId!); setComments(data) }
              catch { /* ignore */ }
            }}
          >
            🔄 Refresh
          </button>
        </div>

        {/* comment list */}
        {comments.length === 0 ? (
          <div className="user-comments-empty">No comments yet. Start the conversation below.</div>
        ) : (
          <div className="user-comments-list">
            {comments.map(c => {
              const isSelf = c.user_role === 'USER'
              const isEngineer = c.user_role === 'ENGINEER'
              return (
                <div key={c.id} className={`user-comment ${isSelf ? 'self' : 'other'}`}>
                  <div className={`user-comment-avatar ${isSelf ? 'user-self' : isEngineer ? 'engineer' : 'other'}`}>
                    {getInitials(c.user_name)}
                  </div>
                  <div className="user-comment-body">
                    <div className="user-comment-info">
                      <span className="user-comment-name">{c.user_name}</span>
                      <span className={`user-comment-role ${isSelf ? 'user-self' : isEngineer ? 'engineer' : ''}`}>
                        {isSelf ? 'You' : isEngineer ? '🔧 Engineer' : c.user_role}
                      </span>
                      <span className="user-comment-time">{formatShortDate(c.created_at)}</span>
                    </div>
                    <div className="user-comment-bubble">
                      {c.content}
                    </div>
                    {c.attachment_filename && (
                      <button
                        className="user-comment-attachment"
                        onClick={() => ticketService.downloadAttachment(c.attachment_path || '', c.attachment_filename || '')}
                      >
                        📎 {c.attachment_filename}
                      </button>
                    )}
                  </div>
                </div>
              )
            })}
            <div ref={commentsEndRef} />
          </div>
        )}

        {/* input */}
        {ticket.status !== 'CLOSED' && ticket.status !== 'RESOLVED' && (
          <div className="user-comment-input-area">
            {commentError && <div className="alert alert-error" style={{ marginBottom: '0.5rem' }}>{commentError}</div>}
            <div className="user-comment-input-wrapper">
              <textarea
                value={newComment}
                onChange={e => setNewComment(e.target.value)}
                placeholder="Type your reply..."
                onKeyDown={e => {
                  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSendComment() }
                }}
              />
            </div>
            <div className="user-comment-input-actions">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <input
                  type="file"
                  ref={fileInputRef}
                  onChange={e => setCommentFile(e.target.files?.[0] || null)}
                  style={{ display: 'none' }}
                />
                <button
                  type="button"
                  className="user-comment-attach-btn"
                  onClick={() => fileInputRef.current?.click()}
                >
                  📎 Attach
                </button>
                {commentFile && (
                  <span className="user-file-name">
                    {commentFile.name}
                    <button
                      type="button"
                      className="user-file-remove"
                      onClick={() => { setCommentFile(null); if (fileInputRef.current) fileInputRef.current.value = '' }}
                    >✕</button>
                  </span>
                )}
              </div>
              <button
                className="user-comment-send-btn"
                onClick={handleSendComment}
                disabled={sendingComment || (!newComment.trim() && !commentFile)}
              >
                {sendingComment ? 'Sending...' : '➤ Send'}
              </button>
            </div>
          </div>
        )}
      </div>
    </Layout>
  )
}
