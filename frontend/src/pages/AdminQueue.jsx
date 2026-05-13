import { useState, useEffect } from 'react'
import { getReviewQueue, submitReview } from '../api'

export default function AdminQueue() {
  const [queue, setQueue] = useState([])
  const [edits, setEdits] = useState({})

  useEffect(() => {
    getReviewQueue().then(setQueue).catch(() => {})
  }, [])

  async function handleApprove(call) {
    const correctResult = edits[call.id] ? { ...(call.result || {}), ...edits[call.id] } : call.result || {}
    try {
      await submitReview({ callId: call.id, correctResult, notes: '' })
      setQueue(q => q.filter(c => c.id !== call.id))
    } catch (_) {}
  }

  function handleEdit(callId, field, value) {
    setEdits(prev => ({ ...prev, [callId]: { ...(prev[callId] || {}), [field]: value } }))
  }

  return (
    <div style={{ maxWidth: 800, margin: '40px auto', padding: '0 24px' }}>
      <h2 style={{ fontSize: 22, fontWeight: 400, marginBottom: 4 }}>Review Queue</h2>
      <p style={{ color: 'var(--color-text-secondary)', fontSize: 14, marginBottom: 24 }}>
        Calls below 80% confidence. Correct and approve to improve the agent.
      </p>
      {queue.length === 0 && (
        <p style={{ color: 'var(--color-text-hint)' }}>No calls need review right now. 🎉</p>
      )}
      {queue.map(call => (
        <div key={call.id} style={{
          background: '#fff', border: '1px solid var(--color-border)',
          borderRadius: 12, padding: 18, marginBottom: 12,
        }}>
          <div style={{ fontWeight: 500, marginBottom: 4 }}>{call.procedure} · {call.payer?.toUpperCase()}</div>
          <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginBottom: 12 }}>
            Score: {((call.score || 0) * 100).toFixed(0)}%
          </div>
          <details style={{ marginBottom: 12 }}>
            <summary style={{ fontSize: 12, cursor: 'pointer', color: 'var(--color-text-secondary)' }}>
              View transcript
            </summary>
            <pre style={{
              fontSize: 11, background: 'var(--color-background)', padding: 10,
              borderRadius: 6, marginTop: 8, whiteSpace: 'pre-wrap',
              maxHeight: 200, overflow: 'auto',
            }}>
              {call.transcript}
            </pre>
          </details>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 12 }}>
            {['covered', 'copay', 'coinsurance', 'prior_auth_required'].map(field => (
              <div key={field}>
                <label style={{ fontSize: 11, color: 'var(--color-text-hint)', display: 'block', marginBottom: 2 }}>
                  {field.replace(/_/g, ' ')}
                </label>
                <input
                  defaultValue={call.result?.[field] ?? ''}
                  onChange={e => handleEdit(call.id, field, e.target.value)}
                  style={{
                    border: '1px solid var(--color-border)', borderRadius: 4,
                    padding: '4px 8px', fontSize: 13, width: '100%',
                  }}
                />
              </div>
            ))}
          </div>
          <button
            onClick={() => handleApprove(call)}
            style={{
              background: 'var(--color-primary)', color: '#fff',
              border: 'none', borderRadius: 20, padding: '6px 18px',
              fontSize: 13, cursor: 'pointer',
            }}
          >
            Approve + Add to Training
          </button>
        </div>
      ))}
    </div>
  )
}
