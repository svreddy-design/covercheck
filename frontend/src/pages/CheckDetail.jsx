import { useParams, useLocation } from 'react-router-dom'
import { useState, useEffect } from 'react'
import { getCheck } from '../api'
import CallProgress from '../components/CallProgress'
import ResultCard from '../components/ResultCard'

export default function CheckDetail() {
  const { callId } = useParams()
  const { state } = useLocation()
  const [check, setCheck] = useState(null)

  useEffect(() => {
    const poll = setInterval(async () => {
      try {
        const data = await getCheck(callId)
        setCheck(data)
        if (data.status === 'success' || data.status === 'failed') {
          clearInterval(poll)
        }
      } catch (_) {}
    }, 2000)
    return () => clearInterval(poll)
  }, [callId])

  const isDone = check?.status === 'success' || check?.status === 'failed'
  const statusLabel = {
    pending: '⏳ Calling...',
    success: '✓ Complete',
    failed: '✗ Failed',
    partial: '~ Partial',
  }[check?.status] || '⏳ Connecting...'

  return (
    <div style={{ maxWidth: 640, margin: '40px auto', padding: '0 24px', display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h2 style={{ fontSize: 22, fontWeight: 400 }}>{check?.procedure || 'Coverage Check'}</h2>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 14, marginTop: 4 }}>
          {check?.payer?.toUpperCase()} ·{' '}
          <span style={{ color: isDone ? 'var(--color-success)' : 'var(--color-primary)', fontWeight: 500 }}>
            {statusLabel}
          </span>
        </p>
      </div>

      {!isDone && state?.roomToken && (
        <div style={{ background: '#fff', border: '1px solid var(--color-border)', borderRadius: 12, padding: 16 }}>
          <p style={{ fontSize: 11, color: 'var(--color-text-hint)', marginBottom: 12, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Live Transcript
          </p>
          <CallProgress roomToken={state.roomToken} />
        </div>
      )}

      {isDone && check?.result && (
        <ResultCard result={check.result} procedure={check.procedure} payer={check.payer} />
      )}
    </div>
  )
}
