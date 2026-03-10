import api from './api'

export interface LoginRequest {
  email: string
  password: string
}

export interface RegisterRequest {
  email: string
  name: string
  password: string
}

export interface ChangePasswordRequest {
  current_password: string
  new_password: string
}

export interface LoginResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: {
    id: number
    email: string
    name: string
    role: string
    department?: string
  }
}

export interface User {
  id: number
  email: string
  name: string
  role: 'USER' | 'ENGINEER' | 'ADMIN' | 'TECH_LEAD'
  is_active?: boolean
  is_temp_password?: boolean
  department?: string
}

export interface RegisterResponse {
  id: number
  email: string
  name: string
  role: string
  is_active: boolean
  is_temp_password: boolean
}

export const authService = {
  async login(credentials: LoginRequest): Promise<LoginResponse> {
    const response = await api.post<LoginResponse>('/auth/login', {
      email: credentials.email,
      password: credentials.password,
    })
    
    if (response.data.access_token) {
      localStorage.setItem('token', response.data.access_token)
      localStorage.setItem('user', JSON.stringify(response.data.user))
    }
    
    return response.data
  },

  async register(data: RegisterRequest): Promise<RegisterResponse> {
    const response = await api.post<RegisterResponse>('/auth/register', data)
    return response.data
  },

  async changePassword(data: ChangePasswordRequest): Promise<{ message: string }> {
    const response = await api.post<{ message: string }>('/auth/change-password', data)
    return response.data
  },
  
  async getCurrentUser(): Promise<User> {
    const response = await api.get<User>('/auth/me')
    return response.data
  },
  
  logout(): void {
    localStorage.removeItem('token')
    localStorage.removeItem('user')
    window.location.href = '/login'
  },
  
  getToken(): string | null {
    return localStorage.getItem('token')
  },
  
  getStoredUser(): User | null {
    const user = localStorage.getItem('user')
    return user ? JSON.parse(user) : null
  },
  
  isAuthenticated(): boolean {
    return !!localStorage.getItem('token')
  },
}
