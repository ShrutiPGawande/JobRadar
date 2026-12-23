function timeAgo(dateStr) {
  if (!dateStr) return ''
  const diff = Math.floor((Date.now() - new Date(dateStr).getTime()) / 86400000)
  if (diff <= 0) return 'today'
  if (diff === 1) return 'yesterday'
  if (diff < 30) return `${diff}d ago`
  return `${Math.floor(diff / 30)}mo ago`
}

const SOURCE_LABEL = {
  remoteok: 'RemoteOK',
  remotive: 'Remotive',
  arbeitnow: 'Arbeitnow',
  jobicy: 'Jobicy',
  themuse: 'The Muse',
  greenhouse: 'Company site',
  lever: 'Company site',
  workday: 'Company site',
  smartrecruiters: 'Company site',
  ashby: 'Company site',
  amazon: 'Amazon',
  adzuna: 'Adzuna',
  jsearch: 'Google Jobs',
  himalayas: 'Himalayas',
  weworkremotely: 'WeWorkRemotely',
  hn_hiring: 'HN Hiring',
  indeed: 'Indeed',
  wellfound: 'Wellfound',
}

export default function JobCard({ job, onSave, index = 0 }) {
  const openUrl = () => window.open(job.url, '_blank', 'noopener,noreferrer')
  return (
    <div
      className="bg-white rounded-2xl border border-gray-200 shadow-sm p-5 flex flex-col gap-3 animate-fade-in-up transition-all duration-200 hover:shadow-lg hover:-translate-y-0.5"
      style={{ animationDelay: `${Math.min(index, 10) * 35}ms` }}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm font-medium text-gray-500 truncate">{job.company}</p>
          <button
            onClick={openUrl}
            className="text-left text-lg font-semibold text-gray-900 hover:text-indigo-600 transition-colors line-clamp-2"
          >
            {job.title}
          </button>
        </div>
        {job.is_remote ? (
          <span className="shrink-0 text-xs bg-emerald-100 text-emerald-700 rounded-full px-2.5 py-1 font-medium">
            Remote
          </span>
        ) : (
          <span className="shrink-0 text-xs bg-amber-100 text-amber-700 rounded-full px-2.5 py-1 font-medium">
            On-site
          </span>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2 text-xs text-gray-500">
        {job.location && (
          <span className="inline-flex items-center gap-1">📍 {job.location}</span>
        )}
        {job.salary_range && (
          <span className="inline-flex items-center gap-1">💰 {job.salary_range}</span>
        )}
        {job.min_experience_years != null && (
          <span className="inline-flex items-center gap-1">
            🧑‍💼 {job.min_experience_years}+ yrs exp
          </span>
        )}
        <span className="inline-flex items-center gap-1">🕑 {timeAgo(job.posted_at)}</span>
        <span className="bg-gray-100 rounded px-2 py-0.5">{SOURCE_LABEL[job.source] || job.source}</span>
      </div>

      {job.tags?.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {job.tags.slice(0, 5).map((t) => (
            <span key={t} className="text-xs bg-indigo-50 text-indigo-700 rounded-full px-2 py-0.5">
              {t}
            </span>
          ))}
        </div>
      )}

      <div className="flex items-center gap-2 pt-1 mt-auto">
        {job.is_saved ? (
          <button
            disabled
            className="text-sm px-3 py-1.5 rounded-lg bg-gray-100 text-gray-400 cursor-not-allowed"
          >
            Saved ✓
          </button>
        ) : (
          <button
            onClick={() => onSave?.(job.id)}
            className="text-sm px-3 py-1.5 rounded-lg bg-indigo-600 text-white hover:bg-indigo-700 transition-colors"
          >
            Save
          </button>
        )}
        <button
          onClick={openUrl}
          className="text-sm px-3 py-1.5 rounded-lg border border-indigo-600 text-indigo-600 hover:bg-indigo-50 transition-colors"
        >
          Apply ↗
        </button>
      </div>
    </div>
  )
}
