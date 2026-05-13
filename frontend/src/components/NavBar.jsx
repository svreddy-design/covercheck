import { Link, useLocation } from 'react-router-dom'

export default function NavBar() {
  const { pathname } = useLocation()
  const linkStyle = (to) => ({
    fontSize: 14,
    textDecoration: 'none',
    color: pathname === to ? 'var(--color-primary)' : 'var(--color-text-secondary)',
    padding: '4px 0',
    borderBottom: pathname === to ? '2px solid var(--color-primary)' : '2px solid transparent',
  })
  return (
    <nav style={{
      background: '#fff',
      borderBottom: '1px solid var(--color-border)',
      padding: '0 24px',
      display: 'flex',
      alignItems: 'center',
      height: 56,
      gap: 32,
    }}>
      <Link to="/" style={{ fontWeight: 600, fontSize: 18, color: 'var(--color-primary)', textDecoration: 'none' }}>
        CoverCheck
      </Link>
      <Link to="/" style={linkStyle('/')}>Home</Link>
      <Link to="/history" style={linkStyle('/history')}>History</Link>
      <Link to="/admin" style={linkStyle('/admin')}>Review Queue</Link>
    </nav>
  )
}
