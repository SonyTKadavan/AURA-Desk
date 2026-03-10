import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export default function Layout({ children, title }: { children: React.ReactNode; title: string }) {
  const { user, logout } = useAuth()
  
  const getRoleBadge = (role: string) => {
    const colors: Record<string, string> = {
      USER: 'badge-open',
      ENGINEER: 'badge-in-progress',
      TECH_LEAD: 'badge-waiting',
      ADMIN: 'badge-resolved',
    }
    return colors[role] || 'badge-open'
  }
  
  const homePath = user?.role === 'ADMIN' ? '/admin' : user?.role === 'TECH_LEAD' ? '/techlead/dashboard' : user?.role === 'ENGINEER' ? '/engineer' : '/user'

  return (
    <div className="layout">
      <header className="header">
        <Link to={homePath} style={{ textDecoration: 'none' }}>
          <h1>🎧 AURA Desk</h1>
        </Link>
        <div className="header-right">
          <span className="header-user">
            {user?.name || user?.email}
            <span className={`badge ${getRoleBadge(user?.role || '')}`} style={{ marginLeft: '0.5rem' }}>
              {user?.role}
            </span>
          </span>
          <Link to="/change-password" className="btn btn-secondary" style={{ marginRight: '0.5rem' }}>
            🔑 Password
          </Link>
          <button className="btn btn-secondary" onClick={logout}>
            Logout
          </button>
        </div>
      </header>
      <main className="main-content">
        <h2 style={{ marginBottom: '1.5rem', color: 'var(--gray-800)' }}>{title}</h2>
        {children}
      </main>
    </div>
  )
}
