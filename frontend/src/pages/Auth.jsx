import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { login as loginApi, register as registerApi, googleLogin } from '../api/auth'
import { useAuth } from '../hooks/useAuth'

export default function Auth() {
  const [tab, setTab] = useState('signin') // 'signin' | 'signup'
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [error, setError] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const { login } = useAuth()
  const navigate = useNavigate()

  const update = (field) => (e) =>
    setForm((prev) => ({ ...prev, [field]: e.target.value }))

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      const call = tab === 'signin'
        ? loginApi({ email: form.email, password: form.password })
        : registerApi({ name: form.name, email: form.email, password: form.password })
      const res = await call
      const { access_token, refresh_token, user } = res.data.data
      login(user, access_token, refresh_token)
      navigate('/feed')
    } catch (err) {
      const e2 = err.response?.data?.error
      setError(e2?.message || e2?.code || 'Something went wrong. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  const switchTab = (next) => {
    setTab(next)
    setError(null)
  }

  const tabClass = (name) =>
    `flex-1 py-2 text-sm font-medium rounded-lg transition-colors ${
      tab === name ? 'bg-white text-gray-900 shadow' : 'text-gray-500 hover:text-gray-700'
    }`

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 px-4">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-lg p-8">
        <h1 className="text-2xl font-bold text-gray-900 text-center mb-1">JobRadar</h1>
        <p className="text-sm text-gray-500 text-center mb-6">
          AI-curated job matches, in one feed.
        </p>

        <div className="flex gap-1 bg-gray-100 rounded-lg p-1 mb-6">
          <button type="button" className={tabClass('signin')} onClick={() => switchTab('signin')}>
            Sign in
          </button>
          <button type="button" className={tabClass('signup')} onClick={() => switchTab('signup')}>
            Create account
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {tab === 'signup' && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Name</label>
              <input
                type="text"
                required
                value={form.name}
                onChange={update('name')}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                placeholder="Ravi Kumar"
              />
            </div>
          )}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={update('email')}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              placeholder="you@example.com"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
            <input
              type="password"
              required
              minLength={tab === 'signup' ? 8 : undefined}
              value={form.password}
              onChange={update('password')}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              placeholder={tab === 'signup' ? 'At least 8 characters' : '••••••••'}
            />
          </div>

          {error && <p className="text-sm text-red-600">{error}</p>}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-indigo-600 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {submitting ? 'Please wait…' : tab === 'signin' ? 'Sign in' : 'Create account'}
          </button>
        </form>

        <div className="flex items-center gap-3 my-5">
          <div className="h-px flex-1 bg-gray-200" />
          <span className="text-xs text-gray-400">or</span>
          <div className="h-px flex-1 bg-gray-200" />
        </div>

        <button
          type="button"
          onClick={googleLogin}
          className="w-full rounded-lg border border-gray-300 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
        >
          Sign in with Google
        </button>
      </div>
    </div>
  )
}
