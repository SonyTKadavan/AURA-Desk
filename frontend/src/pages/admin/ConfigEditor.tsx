import { useState, useEffect } from 'react'
import Layout from '../../components/Layout'
import AdminNav from '../../components/AdminNav'
import { adminService, ConfigEntry } from '../../services/admin.service'

// Per-key save state
interface KeyState {
  value: string
  saving: boolean
  success: boolean
  error: string
}

const CONFIG_META: Record<string, { label: string; type: 'float' | 'select' | 'int'; options?: string[]; min?: number; max?: number; description: string }> = {
  ml_confidence_threshold: {
    label: 'ML Confidence Threshold',
    type: 'float',
    min: 0,
    max: 1,
    description: 'Tickets with ML confidence below this value are flagged for admin review. Range: 0.0 – 1.0.',
  },
  assignment_strategy: {
    label: 'Assignment Strategy',
    type: 'select',
    options: ['lowest_load', 'round_robin'],
    description: 'How new tickets are assigned to engineers within a matching department.',
  },
  max_kb_suggestions: {
    label: 'Max KB Suggestions',
    type: 'int',
    min: 1,
    max: 20,
    description: 'Maximum number of knowledge base articles suggested per ticket.',
  },
}

export default function ConfigEditor() {
  const [entries, setEntries] = useState<ConfigEntry[]>([])
  const [keyState, setKeyState] = useState<Record<string, KeyState>>({})
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')

  useEffect(() => {
    loadConfigs()
  }, [])

  const loadConfigs = async () => {
    setLoading(true)
    setLoadError('')
    try {
      const data = await adminService.getConfig()
      setEntries(data)
      // Initialise per-key state with current values
      const initial: Record<string, KeyState> = {}
      data.forEach(e => {
        initial[e.key] = { value: e.value, saving: false, success: false, error: '' }
      })
      setKeyState(initial)
    } catch (err: any) {
      setLoadError(err.response?.data?.detail || 'Failed to load config')
    } finally {
      setLoading(false)
    }
  }

  const updateKey = (key: string, value: string) => {
    setKeyState(prev => ({
      ...prev,
      [key]: { ...prev[key], value, success: false, error: '' },
    }))
  }

  const save = async (key: string) => {
    const meta = CONFIG_META[key]
    const raw = keyState[key]?.value ?? ''

    // Validate
    if (meta?.type === 'float') {
      const n = parseFloat(raw)
      if (isNaN(n) || n < (meta.min ?? 0) || n > (meta.max ?? 1)) {
        setKeyState(prev => ({ ...prev, [key]: { ...prev[key], error: `Must be a number between ${meta.min} and ${meta.max}` } }))
        return
      }
    } else if (meta?.type === 'int') {
      const n = parseInt(raw, 10)
      if (isNaN(n) || n < (meta.min ?? 1)) {
        setKeyState(prev => ({ ...prev, [key]: { ...prev[key], error: `Must be a positive integer ≥ ${meta.min ?? 1}` } }))
        return
      }
    }

    setKeyState(prev => ({ ...prev, [key]: { ...prev[key], saving: true, error: '', success: false } }))
    try {
      const updated = await adminService.updateConfig(key, raw)
      setEntries(prev => prev.map(e => (e.key === key ? updated : e)))
      setKeyState(prev => ({ ...prev, [key]: { ...prev[key], saving: false, success: true } }))
      setTimeout(() => {
        setKeyState(prev => ({ ...prev, [key]: { ...prev[key], success: false } }))
      }, 2500)
    } catch (err: any) {
      setKeyState(prev => ({
        ...prev,
        [key]: { ...prev[key], saving: false, error: err.response?.data?.detail || 'Save failed' },
      }))
    }
  }

  const orderedKeys = Object.keys(CONFIG_META)
  // Also show any DB keys not in meta (future-proof)
  const extraEntries = entries.filter(e => !orderedKeys.includes(e.key))
  const displayEntries = [
    ...orderedKeys.map(k => entries.find(e => e.key === k)).filter(Boolean) as ConfigEntry[],
    ...extraEntries,
  ]

  return (
    <Layout title="System Config Editor">
      <AdminNav />

      {/* Page Banner */}
      <div className="page-banner">
        <h3>System Configuration</h3>
        <p>Fine-tune ML classification thresholds, ticket assignment strategy, and knowledge base behavior.</p>
      </div>

      <div className="info-tip">
        💡 Each setting is saved individually — click <strong>Save</strong> next to the value you changed.
        Changes take effect immediately for new tickets.
      </div>

      <div className="card" style={{ maxWidth: '720px' }}>
        <div className="card-header">⚙️ System Configuration</div>

        {loadError && <div className="alert alert-error">{loadError}</div>}

        {loading ? (
          <div className="loading">Loading config…</div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
            {displayEntries.map(entry => {
              const meta = CONFIG_META[entry.key]
              const ks = keyState[entry.key] ?? { value: entry.value, saving: false, success: false, error: '' }

              return (
                <div key={entry.key} style={{ borderBottom: '1px solid var(--gray-200)', paddingBottom: '1.25rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.35rem' }}>
                    <div>
                      <span style={{ fontWeight: '600' }}>{meta?.label ?? entry.key}</span>
                      <code style={{ marginLeft: '0.5rem', fontSize: '0.75rem', color: 'var(--gray-500)' }}>{entry.key}</code>
                    </div>
                    {entry.updated_at && (
                      <span style={{ fontSize: '0.7rem', color: 'var(--gray-400)' }}>
                        Updated {new Date(entry.updated_at).toLocaleDateString()}
                      </span>
                    )}
                  </div>

                  {meta?.description && (
                    <p style={{ fontSize: '0.8rem', color: 'var(--gray-600)', marginBottom: '0.5rem' }}>
                      {meta.description}
                    </p>
                  )}

                  <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                    {meta?.type === 'select' ? (
                      <select
                        className="form-input"
                        style={{ maxWidth: '240px' }}
                        value={ks.value}
                        onChange={e => updateKey(entry.key, e.target.value)}
                      >
                        {meta.options?.map(opt => (
                          <option key={opt} value={opt}>{opt}</option>
                        ))}
                      </select>
                    ) : (
                      <input
                        type={meta?.type === 'float' ? 'number' : 'text'}
                        className="form-input"
                        style={{ maxWidth: '180px' }}
                        value={ks.value}
                        step={meta?.type === 'float' ? '0.01' : undefined}
                        min={meta?.min}
                        max={meta?.max}
                        onChange={e => updateKey(entry.key, e.target.value)}
                      />
                    )}

                    <button
                      className="btn btn-primary"
                      style={{ padding: '0.35rem 1rem' }}
                      onClick={() => save(entry.key)}
                      disabled={ks.saving}
                    >
                      {ks.saving ? 'Saving…' : 'Save'}
                    </button>

                    {ks.success && (
                      <span style={{ color: 'var(--success)', fontSize: '0.875rem' }}>✓ Saved</span>
                    )}
                  </div>

                  {ks.error && (
                    <div style={{ color: 'var(--danger)', fontSize: '0.8rem', marginTop: '0.35rem' }}>{ks.error}</div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>
    </Layout>
  )
}
