import { NavLink } from 'react-router-dom'

const links = [
  { to: '/admin', icon: '📊', label: 'Dashboard', end: true },
  { to: '/admin/engineers', icon: '👷', label: 'Engineers' },
  { to: '/admin/config', icon: '⚙️', label: 'Config' },
  { to: '/admin/sla', icon: '⏱', label: 'SLA Policies' },
  { to: '/admin/mappings', icon: '🗂', label: 'Mappings' },
  { to: '/admin/kb', icon: '📖', label: 'Knowledge Base' },
  { to: '/admin/audit', icon: '📜', label: 'Audit Logs' },
]

export default function AdminNav() {
  return (
    <nav className="admin-nav">
      {links.map(({ to, icon, label, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) => isActive ? 'active' : ''}
        >
          <span className="nav-icon">{icon}</span>
          {label}
        </NavLink>
      ))}
    </nav>
  )
}
