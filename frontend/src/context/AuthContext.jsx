import { createContext, useContext, useState, useEffect } from 'react'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = localStorage.getItem('jobradar_access_token')
    if (token) {
      // Fetch current user profile to restore session
      import('../api/profile').then(({ getProfile }) => {
        getProfile()
          .then(res => setUser(res.data.data))
          .catch(() => {
            localStorage.removeItem('jobradar_access_token')
            localStorage.removeItem('jobradar_refresh_token')
          })
          .finally(() => setLoading(false))
      })
    } else {
      setLoading(false)
    }
  }, [])

  const login = (userData, accessToken, refreshToken) => {
    localStorage.setItem('jobradar_access_token', accessToken)
    localStorage.setItem('jobradar_refresh_token', refreshToken)
    setUser(userData)
  }

  const logout = () => {
    localStorage.removeItem('jobradar_access_token')
    localStorage.removeItem('jobradar_refresh_token')
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
