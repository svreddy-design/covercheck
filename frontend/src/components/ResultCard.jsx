function StatBadge({ label, value, variant }) {
  const colors = {
    success: { bg: '#e6f4ea', text: '#137333' },
    error: { bg: '#fce8e6', text: '#c5221f' },
    warning: { bg: '#fef7e0', text: '#b06000' },
    neutral: { bg: 'var(--color-background)', text: 'var(--color-text-primary)' },
  }
  const c = colors[variant] || colors.neutral
  return (
    <div style={{ background: c.bg, borderRadius: 8, padding: '10px 14px' }}>
      <div style={{ fontSize: 10, textTransform: 'uppercase', color: 'var(--color-text-hint)', marginBottom: 2, letterSpacing: '0.05em' }}>
        {label}
      </div>
      <div style={{ fontSize: 16, fontWeight: 700, color: c.text }}>{value}</div>
    </div>
  )
}

export default function ResultCard({ result, procedure, payer }) {
  if (!result) return null
  const { covered, copay, coinsurance, deductible_met, prior_auth_required, notes } = result

  const isUnknown = covered === null || covered === undefined
  const bannerColor = isUnknown ? '#5f6368' : covered ? 'var(--color-primary)' : 'var(--color-error)'
  const iconColor = isUnknown ? '#5f6368' : covered ? 'var(--color-success)' : 'var(--color-error)'
  const icon = isUnknown ? '?' : covered ? '✓' : '✗'
  const summary = isUnknown
    ? `Coverage for ${procedure} could not be determined from the call.`
    : covered
      ? `${procedure} is covered under your ${(payer || '').toUpperCase()} plan.`
      : `${procedure} is not covered under your ${(payer || '').toUpperCase()} plan.`

  return (
    <div style={{ background: '#fff', border: '1px solid var(--color-border)', borderRadius: 12, overflow: 'hidden' }}>
      <div style={{
        background: bannerColor,
        padding: '14px 18px',
        display: 'flex',
        alignItems: 'center',
        gap: 12,
      }}>
        <div style={{
          width: 36, height: 36, borderRadius: '50%',
          background: iconColor,
          border: '2px solid rgba(255,255,255,0.4)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 18, color: '#fff',
        }}>
          {icon}
        </div>
        <div>
          <div style={{ color: '#fff', fontWeight: 600, fontSize: 15 }}>{summary}</div>
          <div style={{ color: 'rgba(255,255,255,0.8)', fontSize: 12, marginTop: 2 }}>
            {isUnknown ? 'Transcript too short — try again' : 'Verified by AI call'}
          </div>
        </div>
      </div>

      {covered && (
        <div style={{ padding: '14px 18px' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 12 }}>
            <StatBadge label="Copay" value={copay != null ? `$${copay}` : 'Not provided'} variant={copay != null ? 'neutral' : 'warning'} />
            <StatBadge label="Coinsurance" value={coinsurance != null ? `${coinsurance}%` : 'Not provided'} variant="neutral" />
            <StatBadge label="Deductible Met" value={deductible_met == null ? 'Unknown' : deductible_met ? 'Yes' : 'No'} variant={deductible_met ? 'success' : 'warning'} />
            <StatBadge label="Prior Auth" value={prior_auth_required == null ? 'Unknown' : prior_auth_required ? 'Required' : 'Not needed'} variant={prior_auth_required ? 'error' : 'success'} />
          </div>
          {prior_auth_required && (
            <div style={{ background: '#fce8e6', borderRadius: 8, padding: '10px 14px', fontSize: 13, color: 'var(--color-error)', display: 'flex', gap: 8 }}>
              <span>⚠️</span>
              <span>Prior authorization required. Ask your doctor to submit a PA before scheduling.</span>
            </div>
          )}
          {notes && <p style={{ marginTop: 10, fontSize: 13, color: 'var(--color-text-secondary)' }}>{notes}</p>}
        </div>
      )}
    </div>
  )
}
