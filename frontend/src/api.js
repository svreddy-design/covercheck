const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export async function getPayers() {
  const res = await fetch(`${BASE}/payers`)
  if (!res.ok) throw new Error('Failed to fetch payers')
  return res.json()
}

export async function createCheck({ procedure, payer, memberId }) {
  const res = await fetch(`${BASE}/checks`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ procedure, payer, member_id: memberId }),
  })
  if (!res.ok) throw new Error('Failed to create check')
  return res.json()
}

export async function getCheck(callId) {
  const res = await fetch(`${BASE}/checks/${callId}`)
  if (!res.ok) throw new Error('Check not found')
  return res.json()
}

export async function getHistory() {
  const res = await fetch(`${BASE}/checks`)
  if (!res.ok) throw new Error('Failed to fetch history')
  return res.json()
}

export async function getReviewQueue() {
  const res = await fetch(`${BASE}/training/queue`)
  if (!res.ok) throw new Error('Failed to fetch queue')
  return res.json()
}

export async function submitReview({ callId, correctResult, notes }) {
  const res = await fetch(`${BASE}/training/review`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ call_id: callId, correct_result: correctResult, notes }),
  })
  if (!res.ok) throw new Error('Failed to submit review')
  return res.json()
}
