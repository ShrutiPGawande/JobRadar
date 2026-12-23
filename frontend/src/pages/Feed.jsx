import { useState, useEffect } from 'react'
import { useJobs } from '../hooks/useJobs'
import { saveJob, getSources } from '../api/jobs'
import Navbar from '../components/Navbar'
import FilterBar from '../components/FilterBar'
import JobCard from '../components/JobCard'
import SkeletonCard from '../components/SkeletonCard'

export default function Feed() {
  const { jobs, meta, loading, error, filters, setFilters, refetch } = useJobs()
  const [sources, setSources] = useState([])
  const [toast, setToast] = useState(null)

  useEffect(() => {
    getSources()
      .then((res) => setSources(res.data.data))
      .catch(() => {})
  }, [])

  const handleSave = async (jobId) => {
    try {
      await saveJob(jobId)
      setToast('Saved to your list ✓')
      refetch()
    } catch (err) {
      setToast(err.response?.data?.error?.message || 'Could not save job')
    }
    setTimeout(() => setToast(null), 2500)
  }

  const page = meta?.page || filters.page
  const totalPages = meta?.total_pages || 1
  const goToPage = (p) => setFilters({ ...filters, page: p })

  return (
    <div className="min-h-screen bg-gradient-to-b from-indigo-50/40 to-gray-50">
      <Navbar />
      <div className="max-w-6xl mx-auto px-4 py-8">
        <div className="mb-6 animate-fade-in">
          <h1 className="text-3xl font-bold text-gray-900">Find your next role</h1>
          <p className="text-gray-500 mt-1">
            Live postings aggregated from RemoteOK, Remotive, Arbeitnow, Jobicy, The Muse & more.
          </p>
        </div>

        <FilterBar filters={filters} onChange={setFilters} sources={sources} />

        <div className="flex items-center justify-between mt-6 mb-3">
          <p className="text-sm text-gray-600">
            {meta ? <><span className="font-semibold text-gray-900">{meta.total}</span> jobs found</> : ' '}
          </p>
        </div>

        {loading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {Array.from({ length: 6 }).map((_, i) => (
              <SkeletonCard key={i} />
            ))}
          </div>
        ) : error ? (
          <div className="text-center py-16">
            <p className="text-red-600 mb-3">{error}</p>
            <button
              onClick={refetch}
              className="px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm hover:bg-indigo-700"
            >
              Retry
            </button>
          </div>
        ) : jobs.length === 0 ? (
          <div className="text-center py-16 text-gray-500 animate-fade-in">
            <p className="text-5xl mb-3">🗂️</p>
            <p>No jobs match your search. Try clearing filters or a broader keyword.</p>
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {jobs.map((job, i) => (
                <JobCard key={job.id} job={job} onSave={handleSave} index={i} />
              ))}
            </div>
            <div className="flex items-center justify-center gap-4 mt-8">
              <button
                disabled={page <= 1}
                onClick={() => goToPage(page - 1)}
                className="px-4 py-2 text-sm border border-gray-300 rounded-lg bg-white disabled:opacity-50 hover:bg-gray-50 transition-colors"
              >
                ← Previous
              </button>
              <span className="text-sm text-gray-600">
                Page {page} of {totalPages}
              </span>
              <button
                disabled={page >= totalPages}
                onClick={() => goToPage(page + 1)}
                className="px-4 py-2 text-sm border border-gray-300 rounded-lg bg-white disabled:opacity-50 hover:bg-gray-50 transition-colors"
              >
                Next →
              </button>
            </div>
          </>
        )}
      </div>

      {toast && (
        <div className="fixed bottom-5 right-5 bg-gray-900 text-white text-sm px-4 py-2.5 rounded-xl shadow-lg animate-fade-in-up">
          {toast}
        </div>
      )}
    </div>
  )
}
