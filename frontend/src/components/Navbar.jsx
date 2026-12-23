import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'

const LINKS = [
  ['/feed', 'Find Jobs'],
  ['/saved', 'Saved'],
  ['/dashboard', 'Dashboard'],
]

export default function Navbar() {
  const { pathname } = useLocation()
  const { logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout()
    navigate('/auth')
  }

  return (
    <nav className="sticky top-0 z-30 flex items-center justify-between bg-white/90 backdrop-blur border-b border-gray-200 px-6 py-3">
      <Link to="/feed" className="flex items-center gap-2 text-xl font-bold text-indigo-600">
        <span className="text-2xl">📡</span> JobRadar
      </Link>
      <div className="flex items-center gap-5">
        <div className="hidden sm:flex gap-4 text-sm">
          {LINKS.map(([to, label]) => (
            <Link
              key={to}
              to={to}
              className={`transition-colors ${
                pathname === to ? 'text-indigo-600 font-semibold' : 'text-gray-600 hover:text-gray-900'
              }`}
            >
              {label}
            </Link>
          ))}
        </div>
        <button
          onClick={handleLogout}
          className="text-sm text-gray-500 hover:text-gray-900 border border-gray-300 rounded-lg px-3 py-1 transition-colors hover:bg-gray-50"
        >
          Log out
        </button>
      </div>
    </nav>
  )
}
