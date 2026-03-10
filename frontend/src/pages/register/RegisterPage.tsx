import { useState, useMemo } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { authService } from '../../services/auth.service'
import '../login/auth.css'

export default function RegisterPage() {
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  // Password strength calculation
  const strength = useMemo(() => {
    if (!password) return { level: 0, label: '', color: '' }
    let score = 0
    if (password.length >= 6) score++
    if (password.length >= 10) score++
    if (/[A-Z]/.test(password)) score++
    if (/[0-9]/.test(password)) score++
    if (/[^A-Za-z0-9]/.test(password)) score++
    if (score <= 1) return { level: 1, label: 'Weak', color: '#dc2626' }
    if (score <= 2) return { level: 2, label: 'Fair', color: '#ea580c' }
    if (score <= 3) return { level: 3, label: 'Good', color: '#ca8a04' }
    if (score <= 4) return { level: 4, label: 'Strong', color: '#16a34a' }
    return { level: 5, label: 'Very Strong', color: '#059669' }
  }, [password])

  const passwordsMatch = confirmPassword && password === confirmPassword

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    if (password.length < 6) { setError('Password must be at least 6 characters'); return }
    if (password !== confirmPassword) { setError('Passwords do not match'); return }
    setLoading(true)
    try {
      await authService.register({ email, name, password })
      setSuccess('Account created successfully! Redirecting to login…')
      setTimeout(() => navigate('/login'), 2000)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Registration failed. Please try again.')
    } finally {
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
            Join the Future<br />of IT Support
          </h1>
          <p className="auth-hero-desc">
            Create your account to start submitting tickets and get AI-powered resolution suggestions from our knowledge base.
          </p>

          <div className="auth-features">
            <div className="auth-feature">
              <span className="auth-feature-icon">🚀</span>
              <div>
                <strong>Instant Setup</strong>
                <p>Start submitting tickets in under a minute</p>
              </div>
            </div>
            <div className="auth-feature">
              <span className="auth-feature-icon">🤖</span>
              <div>
                <strong>AI Self-Service</strong>
                <p>Get instant solutions before waiting for support</p>
              </div>
            </div>
            <div className="auth-feature">
              <span className="auth-feature-icon">📈</span>
              <div>
                <strong>Track Progress</strong>
                <p>Real-time updates on your ticket status &amp; SLA</p>
              </div>
            </div>
            <div className="auth-feature">
              <span className="auth-feature-icon">💬</span>
              <div>
                <strong>Live Comments</strong>
                <p>Communicate directly with assigned engineers</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Right form panel */}
      <div className="auth-form-panel">
        <div className="auth-form-wrapper">
          <div className="auth-nav-links">
            <Link to="/login" className="auth-nav-link">Sign In</Link>
            <Link to="/register" className="auth-nav-link auth-nav-active">Create Account</Link>
          </div>

          <div className="auth-form-header">
            <h2 className="auth-form-title">Create your account</h2>
            <p className="auth-form-subtitle">Fill in the details below to get started</p>
          </div>

          {error && (
            <div className="auth-alert auth-alert-error">
              <span className="auth-alert-icon">⚠</span>
              <span>{error}</span>
            </div>
          )}
          {success && (
            <div className="auth-alert auth-alert-success">
              <span className="auth-alert-icon">✓</span>
              <span>{success}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="auth-form">
            <div className="auth-field">
              <label className="auth-label">Full Name</label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">👤</span>
                <input
                  type="text"
                  className="auth-input"
                  value={name}
                  onChange={e => setName(e.target.value)}
                  placeholder="John Doe"
                  required
                  autoComplete="name"
                />
              </div>
            </div>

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
                  placeholder="Min 6 characters"
                  required
                  autoComplete="new-password"
                />
                <button
                  type="button"
                  className="auth-toggle-pw"
                  onClick={() => setShowPassword(v => !v)}
                  tabIndex={-1}
                >
                  {showPassword ? '🙈' : '👁'}
                </button>
              </div>
              {/* Strength meter */}
              {password && (
                <div className="auth-strength">
                  <div className="auth-strength-bar">
                    {[1, 2, 3, 4, 5].map(i => (
                      <div
                        key={i}
                        className="auth-strength-seg"
                        style={{
                          background: i <= strength.level ? strength.color : '#e5e7eb',
                        }}
                      />
                    ))}
                  </div>
                  <span className="auth-strength-label" style={{ color: strength.color }}>
                    {strength.label}
                  </span>
                </div>
              )}
            </div>

            <div className="auth-field">
              <label className="auth-label">Confirm Password</label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">🔒</span>
                <input
                  type={showConfirm ? 'text' : 'password'}
                  className="auth-input"
                  value={confirmPassword}
                  onChange={e => setConfirmPassword(e.target.value)}
                  placeholder="Re-enter your password"
                  required
                  autoComplete="new-password"
                />
                <button
                  type="button"
                  className="auth-toggle-pw"
                  onClick={() => setShowConfirm(v => !v)}
                  tabIndex={-1}
                >
                  {showConfirm ? '🙈' : '👁'}
                </button>
                {confirmPassword && (
                  <span className="auth-match-indicator" style={{ color: passwordsMatch ? '#16a34a' : '#dc2626' }}>
                    {passwordsMatch ? '✓' : '✕'}
                  </span>
                )}
              </div>
            </div>

            <button type="submit" className="auth-submit" disabled={loading}>
              {loading ? (
                <><span className="auth-spinner" /> Creating account…</>
              ) : (
                'Create Account'
              )}
            </button>
          </form>

          <div className="auth-footer">
            <p>
              Already have an account?{' '}
              <Link to="/login" className="auth-link">Sign in</Link>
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
