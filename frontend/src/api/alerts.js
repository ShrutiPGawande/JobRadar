import client from './client'

export const getAlerts = (params) =>
  client.get('/alerts', { params })

export const markRead = (data) =>
  client.post('/alerts/mark-read', data)
