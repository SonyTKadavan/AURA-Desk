import { useState, useEffect } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import './auth.css'

export default function LoginPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const { login, user } = useAuth()
  const navigate = useNavigate()

  const getRoleRoute = (role: string): string => {
    const roleRoutes: Record<string, string> = {
      USER: '/user',
      ENGINEER: '/engineer',
      TECH_LEAD: '/techlead/dashboard',
      ADMIN: '/admin',
    }
    return roleRoutes[role] || '/user'
  }

  useEffect(() => {
    if (user) {
      navigate(getRoleRoute(user.role), { replace: true })
    }
  }, [user, navigate])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(email, password)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Login failed. Please check your credentials.')
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">
      {/* Left hero panel */}
      <div className="auth-hero">
        <div className="auth-hero-bg">
          <div className="auth-hero-circle auth-hero-circle-1" />
          <div className="auth-hero-circle auth-hero-circle-2" />
          <div className="auth-hero-circle auth-hero-circle-3" />
        </div>

        <div className="auth-hero-content">
          <div className="auth-hero-logo">
            <span className="auth-logo-icon">🎧</span>
            <span className="auth-logo-text">AURA Desk</span>
          </div>
          <h1 className="auth-hero-title">
            AI-Powered<br />Helpdesk Intelligence
          </h1>
          <p className="auth-hero-desc">
            Resolve support tickets faster with ML-driven routing, real-time SLA tracking, and knowledge base–powered suggestions.
          </p>

          <div className="auth-features">
            <div className="auth-feature">
              <span className="auth-feature-icon">⚡</span>
              <div>
                <strong>Smart Classification</strong>
                <p>ML auto-categorizes &amp; prioritizes tickets instantly</p>
              </div>
            </div>
            <div className="auth-feature">
              <span className="auth-feature-icon">🔍</span>
              <div>
                <strong>RAG Knowledge Base</strong>
                <p>16,000+ articles for instant AI-powered suggestions</p>
              </div>
            </div>
            <div className="auth-feature">
              <span className="auth-feature-icon">📊</span>
              <div>
                <strong>SLA Monitoring</strong>
                <p>Real-time breach detection &amp; automatic escalation</p>
              </div>
            </div>
            <div className="auth-feature">
              <span className="auth-feature-icon">🎯</span>
              <div>
                <strong>Intelligent Routing</strong>
                <p>Skill-based assignment with load balancing</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Right form panel */}
      <div className="auth-form-panel">
        <div className="auth-form-wrapper">
          <div className="auth-nav-links">
            <Link to="/login" className="auth-nav-link auth-nav-active">Sign In</Link>
            <Link to="/register" className="auth-nav-link">Create Account</Link>
          </div>

          <div className="auth-form-header">
            <h2 className="auth-form-title">Welcome back</h2>
            <p className="auth-form-subtitle">Enter your credentials to access your account</p>
          </div>

          {error && (
            <div className="auth-alert auth-alert-error">
              <span className="auth-alert-icon">⚠</span>
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="auth-form">
            <div className="auth-field">
              <label className="auth-label">Email Address</label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">✉</span>
                <input
                  type="email"
                  className="auth-input"
                  value={email}
                  onChange={e => setEmail(e.target.value)}
                  placeholder="name@company.com"
                  required
                  autoComplete="email"
                />
              </div>
            </div>

            <div className="auth-field">
              <label className="auth-label">Password</label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">🔒</span>
                <input
                  type={showPassword ? 'text' : 'password'}
                  className="auth-input"
                  value={password}
                  onChange={e => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  required
                  autoComplete="current-password"
                />
                <button
                  type="button"
                  className="auth-toggle-pw"
                  onClick={() => setShowPassword(v => !v)}
                  tabIndex={-1}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? '🙈' : '👁'}
                </button>
              </div>
            </div>

            <button type="submit" className="auth-submit" disabled={loading}>
              {loading ? (
                <><span className="auth-spinner" /> Signing in…</>
              ) : (
                'Sign In'
              )}
            </button>
          </form>

          <div className="auth-footer">
            <p>
              Don't have an account?{' '}
              <Link to="/register" className="auth-link">Create one now</Link>
            </p>
          </div>

          <div className="auth-divider">
            <span>AURA Desk v1.0</span>
          </div>
        </div>
      </div>
    </div>
  )
}
