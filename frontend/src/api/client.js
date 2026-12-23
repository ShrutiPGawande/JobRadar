import axios from 'axios'

const client = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  headers: { 'Content-Type': 'application/json' }
})

// Request interceptor — attach Bearer token
client.interceptors.request.use(config => {
  const token = localStorage.getItem('jobradar_access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Response interceptor — handle 401, refresh token, retry once
client.interceptors.response.use(
  response => response,
  async error => {
    const original = error.config
    if (error.response?.status === 401 && !original._retry) {
      original._retry = true
      try {
        const refresh = localStorage.getItem('jobradar_refresh_token')
        if (!refresh) throw new Error('No refresh token')
        const res = await axios.post(
          `${import.meta.env.VITE_API_BASE_URL}/auth/refresh`,
          { refresh_token: refresh }
        )
        const newToken = res.data.data.access_token
        localStorage.setItem('jobradar_access_token', newToken)
        original.headers.Authorization = `Bearer ${newToken}`
        return client(original)
      } catch {
        localStorage.removeItem('jobradar_access_token')
        localStorage.removeItem('jobradar_refresh_token')
        window.location.href = '/auth'
      }
    }
    return Promise.reject(error)
  }
)

export default client
