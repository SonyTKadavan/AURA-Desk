import { useState, useRef } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import Layout from '../../components/Layout'
import { ticketService, CreateTicketRequest, KBArticle } from '../../services/ticket.service'

type Step = 'create' | 'suggestions' | 'complete'

export default function CreateTicket() {
  const navigate = useNavigate()
  const [step, setStep] = useState<Step>('create')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // Form data
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [attachedFile, setAttachedFile] = useState<File | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  // Ticket and KB data
  const [ticketId, setTicketId] = useState('')
  const [kbArticles, setKbArticles] = useState<KBArticle[]>([])
  const [summary, setSummary] = useState('')
  const [llmSuccess, setLlmSuccess] = useState(false)

  /* ---------- handlers (unchanged) ---------- */
  const handleCreateTicket = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const ticket = await ticketService.createTicket({
        title,
        description,
      } as CreateTicketRequest)
      setTicketId(ticket.ticket_id)
      if (attachedFile) {
        try { await ticketService.uploadAttachment(ticket.ticket_id, attachedFile) } catch { /* continue */ }
      }
      const kbResponse = await ticketService.getKBSuggestions(ticket.ticket_id)
      setKbArticles(kbResponse.kb_articles)
      setSummary(kbResponse.summary || '')
      setLlmSuccess(kbResponse.llm_success)
      setStep('suggestions')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create ticket')
    } finally {
      setLoading(false)
    }
  }

  const handleSelfResolve = async () => {
    setLoading(true)
    try { await ticketService.selfResolve(ticketId); setStep('complete') }
    catch (err: any) { setError(err.response?.data?.detail || 'Failed to mark as resolved') }
    finally { setLoading(false) }
  }

  const handleEscalate = async () => {
    setLoading(true)
    try { await ticketService.classifyAndAssign(ticketId); setStep('complete') }
    catch (err: any) { setError(err.response?.data?.detail || 'Failed to escalate ticket') }
    finally { setLoading(false) }
  }

  /* ---------- stepper ---------- */
  const steps = [
    { label: 'Describe Issue', num: 1 },
    { label: 'KB Suggestions', num: 2 },
    { label: 'Done', num: 3 },
  ]

  const stepIndex = step === 'create' ? 0 : step === 'suggestions' ? 1 : 2

  const Stepper = () => (
    <div className="user-stepper">
      {steps.map((s, i) => (
        <div key={s.num} style={{ display: 'flex', alignItems: 'center' }}>
          <div className={`user-step ${i < stepIndex ? 'completed' : i === stepIndex ? 'active' : ''}`}>
            <div className="user-step-circle">
              {i < stepIndex ? '✓' : s.num}
            </div>
            <span className="user-step-label">{s.label}</span>
          </div>
          {i < steps.length - 1 && (
            <div className={`user-step-line ${i < stepIndex ? 'done' : ''}`} />
          )}
        </div>
      ))}
    </div>
  )

  const getMatchLevel = (score: number) => {
    if (score >= 0.7) return 'high'
    if (score >= 0.4) return 'medium'
    return 'low'
  }

  /* ---------- COMPLETE step ---------- */
  if (step === 'complete') {
    return (
      <Layout title="Ticket Submitted">
        <Link to="/user" className="user-detail-back">← Back to My Tickets</Link>
        <Stepper />
        <div className="user-complete-card">
          <div className="user-complete-icon">🎉</div>
          <div className="user-complete-title">Ticket Submitted!</div>
          <div className="user-complete-text">
            Your support ticket has been created and is being processed.
          </div>
          <div className="user-complete-ticket-id">{ticketId}</div>
          <div className="user-complete-actions">
            <button className="btn btn-primary" onClick={() => navigate('/user')}>
              View My Tickets
            </button>
            <button className="btn btn-secondary" onClick={() => {
              setStep('create'); setTitle(''); setDescription('');
              setTicketId(''); setKbArticles([]); setAttachedFile(null)
            }}>
              Create Another
            </button>
          </div>
        </div>
      </Layout>
    )
  }

  /* ---------- SUGGESTIONS step ---------- */
  if (step === 'suggestions') {
    return (
      <Layout title="Knowledge Base Suggestions">
        <Link to="/user" className="user-detail-back">← Back to My Tickets</Link>
        <Stepper />
        <div className="user-kb-container">
          {/* banner */}
          <div className="user-kb-banner">
            <span className="user-kb-banner-icon">{kbArticles.length > 0 ? '🔍' : '📭'}</span>
            <div className="user-kb-banner-text">
              <div className="user-kb-banner-title">
                {kbArticles.length > 0
                  ? 'We found some articles that might help'
                  : 'No matching articles found'}
              </div>
              <div className="user-kb-banner-desc">
                {kbArticles.length > 0
                  ? 'Review these suggestions before escalating to an engineer.'
                  : 'You can escalate this ticket to an engineer for further assistance.'}
              </div>
            </div>
          </div>

          {error && <div className="alert alert-error">{error}</div>}

          {/* AI summary */}
          {llmSuccess && summary && (
            <div className="user-ai-summary">
              <div className="user-ai-summary-header">🤖 AI Summary</div>
              <div className="user-ai-summary-body">{summary}</div>
            </div>
          )}

          {/* articles */}
          <div className="user-kb-articles-header">
            📚 Related Articles
            <span className="user-comments-count">{kbArticles.length}</span>
          </div>

          {kbArticles.length === 0 ? (
            <div className="user-kb-article" style={{ textAlign: 'center', color: '#94a3b8' }}>
              No relevant articles found in the knowledge base.
            </div>
          ) : (
            kbArticles.map((article, idx) => (
              <div key={idx} className="user-kb-article">
                <div className="user-kb-article-header">
                  <span className="user-kb-article-title">{article.title}</span>
                  <span className={`user-kb-match-badge ${getMatchLevel(article.similarity_score)}`}>
                    {(article.similarity_score * 100).toFixed(0)}% match
                  </span>
                </div>
                <div className="user-kb-article-section">
                  <strong>Problem:</strong> {(article.problem || '').substring(0, 200)}
                  {(article.problem || '').length > 200 && '...'}
                </div>
                <div className="user-kb-article-section">
                  <strong>Resolution:</strong> {(article.resolution || '').substring(0, 300)}
                  {(article.resolution || '').length > 300 && '...'}
                </div>
                <div className="user-kb-article-category">
                  <span className="badge badge-open">{article.metadata?.category || 'General'}</span>
                </div>
              </div>
            ))
          )}

          {/* action card */}
          <div className="user-kb-action-card">
            <div className="user-kb-action-title">Did these suggestions help resolve your issue?</div>
            <div className="user-kb-action-buttons">
              {kbArticles.length > 0 && (
                <button className="btn btn-success" onClick={handleSelfResolve} disabled={loading}>
                  ✓ Yes, Mark as Self-Resolved
                </button>
              )}
              <button className="btn btn-primary" onClick={handleEscalate} disabled={loading}>
                No, Escalate to Engineer
              </button>
              <button className="btn btn-secondary" onClick={() => navigate('/user')} disabled={loading}>
                Cancel
              </button>
            </div>
          </div>
        </div>
      </Layout>
    )
  }

  /* ---------- CREATE step ---------- */
  return (
    <Layout title="Create New Ticket">
      <Link to="/user" className="user-detail-back">← Back to My Tickets</Link>
      <Stepper />
      <div className="user-form-card">
        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleCreateTicket}>
          <div className="form-group">
            <label className="form-label">Title</label>
            <input
              type="text"
              className="form-input"
              value={title}
              onChange={e => setTitle(e.target.value)}
              placeholder="Brief description of your issue"
              required
            />
          </div>

          <div className="form-group">
            <label className="form-label">Description</label>
            <textarea
              className="form-textarea"
              value={description}
              onChange={e => setDescription(e.target.value)}
              placeholder="Provide detailed information about your issue..."
              required
            />
          </div>

          <div className="form-group">
            <label className="form-label">Attachment (optional)</label>
            <div className="user-file-upload">
              <input
                type="file"
                ref={fileInputRef}
                onChange={e => setAttachedFile(e.target.files?.[0] || null)}
                style={{ display: 'none' }}
              />
              <button
                type="button"
                className="user-file-upload-btn"
                onClick={() => fileInputRef.current?.click()}
              >
                📎 Choose File
              </button>
              {attachedFile ? (
                <span className="user-file-name">
                  {attachedFile.name}
                  <button
                    type="button"
                    className="user-file-remove"
                    onClick={() => { setAttachedFile(null); if (fileInputRef.current) fileInputRef.current.value = '' }}
                  >✕</button>
                </span>
              ) : (
                <span style={{ fontSize: '0.82rem', color: '#94a3b8' }}>No file selected</span>
              )}
            </div>
          </div>

          <div className="user-form-actions">
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? 'Creating...' : 'Create Ticket & Get Suggestions'}
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => navigate('/user')}>
              Cancel
            </button>
          </div>
        </form>
      </div>
    </Layout>
  )
}
