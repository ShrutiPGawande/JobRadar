import { useState } from 'react'
import { DEFAULT_FILTERS, EXPERIENCE_BUCKETS } from '../hooks/useJobs'

const SOURCE_LABEL = {
  remoteok: 'RemoteOK',
  remotive: 'Remotive',
  arbeitnow: 'Arbeitnow',
  jobicy: 'Jobicy',
  themuse: 'The Muse',
  greenhouse: 'Company sites',
  lever: 'Company sites',
  workday: 'Company sites',
  smartrecruiters: 'Company sites',
  ashby: 'Company sites',
  amazon: 'Amazon',
  adzuna: 'Adzuna',
  jsearch: 'Google Jobs',
  himalayas: 'Himalayas',
  weworkremotely: 'WeWorkRemotely',
  hn_hiring: 'HN Hiring',
  indeed: 'Indeed',
  wellfound: 'Wellfound',
}

export default function FilterBar({ filters, onChange, sources = [] }) {
  // Text searches apply on submit; toggles/selects apply immediately.
  const [q, setQ] = useState(filters.q)
  const [company, setCompany] = useState(filters.company)
  const [location, setLocation] = useState(filters.location)

  const apply = (patch) => onChange({ ...filters, ...patch, page: 1 })
  const submitSearch = (e) => {
    e.preventDefault()
    apply({ q, company, location })
  }
  const selectedSources = filters.sources ? filters.sources.split(',') : []
  const toggleSource = (value) => {
    const next = selectedSources.includes(value)
      ? selectedSources.filter((s) => s !== value)
      : [...selectedSources, value]
    apply({ sources: next.length ? next.join(',') : null })
  }
  const reset = () => {
    setQ('')
    setCompany('')
    setLocation('')
    onChange({ ...DEFAULT_FILTERS })
  }

  const inputCls =
    'rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500'

  return (
    <div className="bg-white border border-gray-200 rounded-2xl p-4 shadow-sm space-y-4">
      <form onSubmit={submitSearch} className="grid grid-cols-1 md:grid-cols-[1fr_1fr_1fr_auto] gap-3">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="🔎 Role, title or keyword (e.g. React, nurse)"
          className={inputCls}
        />
        <input
          value={company}
          onChange={(e) => setCompany(e.target.value)}
          placeholder="🏢 Company"
          className={inputCls}
        />
        <input
          value={location}
          onChange={(e) => setLocation(e.target.value)}
          placeholder="📍 Location (e.g. Berlin, USA)"
          className={inputCls}
        />
        <button
          type="submit"
          className="rounded-lg bg-indigo-600 text-white text-sm font-medium px-5 py-2 hover:bg-indigo-700 transition-colors"
        >
          Search
        </button>
      </form>

      <div className="flex flex-wrap items-center gap-3 text-sm">
        <select
          value={filters.work_mode}
          onChange={(e) => apply({ work_mode: e.target.value })}
          className="border border-gray-300 rounded-lg px-2 py-1.5"
          title="Work location"
        >
          <option value="any">🌐 Remote & On-site</option>
          <option value="remote">🏠 Remote only</option>
          <option value="onsite">🏢 On-site only</option>
        </select>

        <select
          value={filters.experience}
          onChange={(e) => apply({ experience: e.target.value })}
          className="border border-gray-300 rounded-lg px-2 py-1.5"
          title="Years of experience"
        >
          <option value="">Any experience</option>
          {Object.entries(EXPERIENCE_BUCKETS).map(([key, b]) => (
            <option key={key} value={key}>
              {b.label}
            </option>
          ))}
        </select>

        <select
          value={filters.posted_within_days}
          onChange={(e) => apply({ posted_within_days: Number(e.target.value) })}
          className="border border-gray-300 rounded-lg px-2 py-1.5"
        >
          <option value={1}>Past 24h</option>
          <option value={3}>Past 3 days</option>
          <option value={7}>Past week</option>
          <option value={30}>Past month</option>
          <option value={0}>Any time (last 60d)</option>
        </select>

        <select
          value={filters.sort_by}
          onChange={(e) => apply({ sort_by: e.target.value })}
          className="border border-gray-300 rounded-lg px-2 py-1.5"
        >
          <option value="posted_at">Newest posted</option>
          <option value="scraped_at">Recently added</option>
        </select>

        <button onClick={reset} className="ml-auto text-gray-500 hover:text-gray-800 underline">
          Reset
        </button>
      </div>

      {sources.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {sources.map((s) => {
            const active = selectedSources.includes(s.source)
            return (
              <button
                key={s.source}
                onClick={() => toggleSource(s.source)}
                className={`text-xs rounded-full px-3 py-1 border transition-colors ${
                  active
                    ? 'bg-indigo-600 text-white border-indigo-600'
                    : 'bg-white text-gray-600 border-gray-300 hover:border-indigo-400'
                }`}
              >
                {SOURCE_LABEL[s.source] || s.source} ({s.count})
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}
