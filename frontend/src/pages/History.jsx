import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { getHistory } from '../api'

const STATUS_MAP = {
  success: { label: 'Covered', color: '#137333', bg: '#e6f4ea' },
  partial: { label: 'Partial', color: '#b06000', bg: '#fef7e0' },
  failed: { label: 'Failed', color: '#c5221f', bg: '#fce8e6' },
  pending: { label: 'In progress', color: '#1967d2', bg: '#e8f0fe' },
}

export default function History() {
  const [checks, setChecks] = useState([])

  useEffect(() => {
    getHistory().then(setChecks).catch(() => {})
  }, [])

  return (
    <div style={{ maxWidth: 720, margin: '40px auto', padding: '0 24px' }}>
      <h2 style={{ fontSize: 22, fontWeight: 400, marginBottom: 20 }}>Recent Checks</h2>
      {checks.length === 0 && (
        <p style={{ color: 'var(--color-text-hint)' }}>
          No checks yet.{' '}
          <Link to="/" style={{ color: 'var(--color-primary)' }}>Start one →</Link>
        </p>
      )}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {checks.map(check => {
          const s = STATUS_MAP[check.status] || STATUS_MAP.pending
          return (
            <Link key={check.id} to={`/checks/${check.id}`} style={{ textDecoration: 'none' }}>
              <div style={{
                background: '#fff', border: '1px solid var(--color-border)',
                borderRadius: 10, padding: '14px 18px',
                display: 'flex', alignItems: 'center', gap: 16,
              }}>
                <div style={{ flex: 1 }}>
                  <div style={{ fontWeight: 500, fontSize: 14 }}>{check.procedure}</div>
                  <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 2 }}>
                    {check.payer?.toUpperCase()} · {check.created_at ? new Date(check.created_at).toLocaleDateString() : ''}
                  </div>
                </div>
                <div style={{ background: s.bg, color: s.color, borderRadius: 12, padding: '3px 12px', fontSize: 12, fontWeight: 500 }}>
                  {s.label}
                </div>
                {check.result?.copay != null && (
                  <div style={{ fontSize: 13, color: 'var(--color-text-secondary)' }}>${check.result.copay} copay</div>
                )}
              </div>
            </Link>
          )
        })}
      </div>
    </div>
  )
}
