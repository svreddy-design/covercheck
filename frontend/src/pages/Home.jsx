import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { getPayers, createCheck } from '../api'

const QUICK_CHIPS = ['MRI Scan', 'Therapy', 'Surgery', 'Lab Work', 'X-Ray', 'Physical Therapy']

const inputStyle = {
  width: '100%',
  padding: '12px 16px',
  border: '1px solid var(--color-border)',
  borderRadius: 'var(--radius-lg)',
  fontSize: 14,
  outline: 'none',
  background: 'var(--color-background)',
  color: 'var(--color-text-primary)',
}

const chipBase = {
  padding: '4px 14px',
  borderRadius: 12,
  border: '1px solid var(--color-border)',
  background: '#fff',
  color: 'var(--color-text-secondary)',
  fontSize: 13,
  cursor: 'pointer',
}

export default function Home() {
  const [payers, setPayers] = useState([])
  const [procedure, setProcedure] = useState('')
  const [payer, setPayer] = useState('')
  const [memberId, setMemberId] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    getPayers().then(setPayers).catch(() => {})
  }, [])

  async function handleSubmit(e) {
    e.preventDefault()
    if (!procedure || !payer || !memberId) return
    setLoading(true)
    setError('')
    try {
      const data = await createCheck({ procedure, payer, memberId })
      navigate(`/checks/${data.call_id}`, {
        state: { roomToken: data.room_token, roomName: data.room_name },
      })
    } catch (err) {
      setError('Failed to start check. Make sure the API is running.')
    } finally {
      setLoading(false)
    }
  }

  const isDisabled = !procedure || !payer || !memberId || loading

  return (
    <div style={{ maxWidth: 600, margin: '64px auto', padding: '0 24px' }}>
      <h1 style={{ fontSize: 28, fontWeight: 400, marginBottom: 8 }}>Check your coverage</h1>
      <p style={{ color: 'var(--color-text-secondary)', marginBottom: 32 }}>
        We'll call your insurance company and get the details for you.
      </p>

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <input
          value={procedure}
          onChange={e => setProcedure(e.target.value)}
          placeholder="🔍  Enter a procedure or treatment..."
          style={inputStyle}
        />

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {QUICK_CHIPS.map(chip => (
            <button
              key={chip}
              type="button"
              onClick={() => setProcedure(chip)}
              style={{
                ...chipBase,
                ...(procedure === chip ? {
                  background: 'var(--color-primary-light)',
                  color: 'var(--color-primary)',
                  borderColor: 'var(--color-primary)',
                } : {}),
              }}
            >
              {chip}
            </button>
          ))}
        </div>

        <select
          value={payer}
          onChange={e => setPayer(e.target.value)}
          style={inputStyle}
        >
          <option value="">Select insurance company...</option>
          {payers.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>

        <input
          value={memberId}
          onChange={e => setMemberId(e.target.value)}
          placeholder="Member ID"
          style={inputStyle}
        />

        {error && <p style={{ color: 'var(--color-error)', fontSize: 13 }}>{error}</p>}

        <button
          type="submit"
          disabled={isDisabled}
          style={{
            padding: '12px 24px',
            background: isDisabled ? 'var(--color-border)' : 'var(--color-primary)',
            color: isDisabled ? 'var(--color-text-hint)' : '#fff',
            border: 'none',
            borderRadius: 'var(--radius-lg)',
            fontSize: 14,
            fontWeight: 500,
            cursor: isDisabled ? 'not-allowed' : 'pointer',
          }}
        >
          {loading ? 'Starting check...' : 'Check Coverage'}
        </button>
      </form>
    </div>
  )
}
