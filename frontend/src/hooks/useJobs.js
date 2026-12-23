import { useState, useEffect, useCallback } from 'react'
import { getJobs } from '../api/jobs'

// Experience buckets → the years-of-experience range a job requires. Selecting a bucket
// returns only jobs whose stated requirement falls in that range.
export const EXPERIENCE_BUCKETS = {
  entry: { label: 'Fresher / Entry (0–1 yrs)', exp_max: 1 },
  junior: { label: 'Junior (2–3 yrs)', exp_min: 2, exp_max: 3 },
  mid: { label: 'Mid (4–6 yrs)', exp_min: 4, exp_max: 6 },
  senior: { label: 'Senior (7+ yrs)', exp_min: 7 },
}

export const DEFAULT_FILTERS = {
  q: '',
  company: '',
  location: '',
  work_mode: 'any', // any | remote | onsite
  experience: '', // '' | entry | junior | mid | senior
  sources: null,
  posted_within_days: 30, // default to recent openings only
  sort_by: 'posted_at',
  page: 1,
  page_size: 20,
}

export function useJobs() {
  const [jobs, setJobs] = useState([])
  const [meta, setMeta] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [filters, setFilters] = useState(DEFAULT_FILTERS)

  const fetchJobs = useCallback(async () => {
    setLoading(true)
    setError(null)
    // Only send params that are actually set (avoids empty filters).
    const params = {
      page: filters.page,
      page_size: filters.page_size,
      sort_by: filters.sort_by,
    }
    if (filters.q) params.q = filters.q
    if (filters.company) params.company = filters.company
    if (filters.location) params.location = filters.location
    if (filters.work_mode && filters.work_mode !== 'any') params.work_mode = filters.work_mode
    const bucket = EXPERIENCE_BUCKETS[filters.experience]
    if (bucket) {
      if (bucket.exp_min !== undefined) params.exp_min = bucket.exp_min
      if (bucket.exp_max !== undefined) params.exp_max = bucket.exp_max
    }
    if (filters.sources) params.sources = filters.sources
    if (filters.posted_within_days) params.posted_within_days = filters.posted_within_days
    try {
      const res = await getJobs(params)
      setJobs(res.data.data)
      setMeta(res.data.meta)
    } catch (err) {
      setError(err.response?.data?.error?.message || 'Failed to load jobs')
    } finally {
      setLoading(false)
    }
  }, [filters])

  useEffect(() => {
    fetchJobs()
  }, [fetchJobs])

  return { jobs, meta, loading, error, filters, setFilters, refetch: fetchJobs }
}
