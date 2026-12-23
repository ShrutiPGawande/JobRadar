import { useEffect } from 'react'
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  useNavigate,
  useSearchParams,
} from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import { getProfile } from './api/profile'
import Auth from './pages/Auth'
import Feed from './pages/Feed'
import Dashboard from './pages/Dashboard'
import Saved from './pages/Saved'

function Spinner() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="h-10 w-10 animate-spin rounded-full border-4 border-gray-200 border-t-indigo-600" />
    </div>
  )
}

function AuthGuard({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <Spinner />
  if (!user) return <Navigate to="/auth" replace />
  return children
}

// Handles the Google OAuth redirect: {FRONTEND_URL}/auth/callback?token=...&refresh=...
function AuthCallback() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()

  useEffect(() => {
    const token = params.get('token')
    const refresh = params.get('refresh')
    if (!token || !refresh) {
      navigate('/auth', { replace: true })
      return
    }
    localStorage.setItem('jobradar_access_token', token)
    localStorage.setItem('jobradar_refresh_token', refresh)
    getProfile()
      .then((res) => {
        login(res.data.data, token, refresh)
        navigate('/feed', { replace: true })
      })
      .catch(() => navigate('/auth', { replace: true }))
  }, [params, login, navigate])

  return <Spinner />
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/auth" element={<Auth />} />
          <Route path="/auth/callback" element={<AuthCallback />} />
          <Route path="/feed" element={<AuthGuard><Feed /></AuthGuard>} />
          <Route path="/dashboard" element={<AuthGuard><Dashboard /></AuthGuard>} />
          <Route path="/saved" element={<AuthGuard><Saved /></AuthGuard>} />
          <Route path="/" element={<Navigate to="/feed" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
