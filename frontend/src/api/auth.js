import client from './client'

export const register = (data) =>
  client.post('/auth/register', data)

export const login = (data) =>
  client.post('/auth/login', data)

export const refreshToken = (refresh_token) =>
  client.post('/auth/refresh', { refresh_token })

export const googleLogin = () =>
  window.location.href =
    `${import.meta.env.VITE_API_BASE_URL}/auth/google`
