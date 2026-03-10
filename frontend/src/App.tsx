import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import ProtectedRoute from './components/ProtectedRoute'
import ErrorBoundary from './components/ErrorBoundary'
import LoginPage from './pages/login/LoginPage'
import RegisterPage from './pages/register/RegisterPage'
import ChangePasswordPage from './pages/settings/ChangePasswordPage'
import UserDashboard from './pages/user/UserDashboard'
import CreateTicket from './pages/user/CreateTicket'
import TicketDetail from './pages/user/TicketDetail'
import EngineerDashboard from './pages/engineer/EngineerDashboard'
import EngineerTicketDetail from './pages/engineer/EngineerTicketDetail'
import AdminDashboard from './pages/admin/AdminDashboard'
import EngineerManagement from './pages/admin/EngineerManagement'
import ConfigEditor from './pages/admin/ConfigEditor'
import SLAPolicyEditor from './pages/admin/SLAPolicyEditor'
import CategoryMappings from './pages/admin/CategoryMappings'
import AuditLogViewer from './pages/admin/AuditLogViewer'
import KBManagement from './pages/admin/KBManagement'
import TechLeadDashboard from './pages/techlead/TechLeadDashboard'

function App() {
  return (
    <ErrorBoundary>
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          
          {/* Protected - All authenticated users */}
          <Route path="/change-password" element={
            <ProtectedRoute allowedRoles={['USER', 'ENGINEER', 'TECH_LEAD', 'ADMIN']}>
              <ChangePasswordPage />
            </ProtectedRoute>
          } />
          
          {/* User Routes */}
          <Route path="/user" element={
            <ProtectedRoute allowedRoles={['USER']}>
              <UserDashboard />
            </ProtectedRoute>
          } />
          <Route path="/user/create-ticket" element={
            <ProtectedRoute allowedRoles={['USER']}>
              <CreateTicket />
            </ProtectedRoute>
          } />
          <Route path="/user/ticket/:ticketId" element={
            <ProtectedRoute allowedRoles={['USER']}>
              <TicketDetail />
            </ProtectedRoute>
          } />
          
          {/* Engineer Routes */}
          <Route path="/engineer" element={
            <ProtectedRoute allowedRoles={['ENGINEER', 'TECH_LEAD']}>
              <EngineerDashboard />
            </ProtectedRoute>
          } />
          <Route path="/engineer/ticket/:ticketId" element={
            <ProtectedRoute allowedRoles={['ENGINEER', 'TECH_LEAD']}>
              <EngineerTicketDetail />
            </ProtectedRoute>
          } />
          
          {/* Admin Routes */}
          <Route path="/admin" element={
            <ProtectedRoute allowedRoles={['ADMIN']}>
              <AdminDashboard />
            </ProtectedRoute>
          } />
          <Route path="/admin/engineers" element={
            <ProtectedRoute allowedRoles={['ADMIN']}>
              <EngineerManagement />
            </ProtectedRoute>
          } />
          <Route path="/admin/config" element={
            <ProtectedRoute allowedRoles={['ADMIN']}>
              <ConfigEditor />
            </ProtectedRoute>
          } />
          <Route path="/admin/sla" element={
            <ProtectedRoute allowedRoles={['ADMIN']}>
              <SLAPolicyEditor />
            </ProtectedRoute>
          } />
          <Route path="/admin/mappings" element={
            <ProtectedRoute allowedRoles={['ADMIN']}>
              <CategoryMappings />
            </ProtectedRoute>
          } />
          <Route path="/admin/audit" element={
            <ProtectedRoute allowedRoles={['ADMIN']}>
              <AuditLogViewer />
            </ProtectedRoute>
          } />
          <Route path="/admin/kb" element={
            <ProtectedRoute allowedRoles={['ADMIN']}>
              <KBManagement />
            </ProtectedRoute>
          } />

          {/* Tech Lead Routes */}
          <Route path="/techlead/dashboard" element={
            <ProtectedRoute allowedRoles={['TECH_LEAD']}>
              <TechLeadDashboard />
            </ProtectedRoute>
          } />
          
          {/* Default redirect */}
          <Route path="/" element={<Navigate to="/login" replace />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
    </ErrorBoundary>
  )
}

export default App
