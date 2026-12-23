import client from './client'

export const getSaved = () =>
  client.get('/saved')

export const updateStatus = (savedJobId, data) =>
  client.put(`/saved/${savedJobId}/status`, data)

export const deleteSaved = (savedJobId) =>
  client.delete(`/saved/${savedJobId}`)
