import client from './client'

export const getJobs = (params) =>
  client.get('/jobs', { params })

export const getSources = () =>
  client.get('/jobs/sources')

export const getJob = (jobId) =>
  client.get(`/jobs/${jobId}`)

export const saveJob = (jobId) =>
  client.post(`/jobs/${jobId}/save`)
