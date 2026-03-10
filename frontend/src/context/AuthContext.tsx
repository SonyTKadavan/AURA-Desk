import { createContext, useContext, useState, useEffect, ReactNode } from 'react'
import { authService, User } from '../services/auth.service'

interface AuthContextType {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
  isAuthenticated: boolean
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  
  useEffect(() => {
    // Check for existing session
    const loadUser = async () => {
      if (authService.isAuthenticated()) {
        try {
          // Try to get stored user first
          const storedUser = authService.getStoredUser()
          if (storedUser) {
            setUser(storedUser as User)
          } else {
            const userData = await authService.getCurrentUser()
            setUser(userData)
          }
        } catch {
          authService.logout()
        }
      }
      setLoading(false)
    }
    loadUser()
  }, [])
  
  const login = async (email: string, password: string) => {
    const response = await authService.login({ email, password })
    setUser(response.user as User)
  }
  
  const logout = () => {
    authService.logout()
    setUser(null)
  }
  
  return (
    <AuthContext.Provider value={{
      user,
      loading,
      login,
      logout,
      isAuthenticated: !!user,
    }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
