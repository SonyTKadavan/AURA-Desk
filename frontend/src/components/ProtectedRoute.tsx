import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ReactNode } from 'react'

interface ProtectedRouteProps {
  children: ReactNode
  allowedRoles?: string[]
}

export default function ProtectedRoute({ children, allowedRoles }: ProtectedRouteProps) {
  const { user, loading, isAuthenticated } = useAuth()
  
  if (loading) {
    return (
      <div className="loading">
        <span>Loading...</span>
      </div>
    )
  }
  
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }
  
  if (allowedRoles && user && !allowedRoles.includes(user.role)) {
    // Redirect to appropriate dashboard based on role
    const roleRoutes: Record<string, string> = {
      USER: '/user',
      ENGINEER: '/engineer',
      TECH_LEAD: '/techlead/dashboard',
      ADMIN: '/admin',
    }
    return <Navigate to={roleRoutes[user.role] || '/login'} replace />
  }
  
  return <>{children}</>
}
