import { useState, useEffect } from 'react'
import client from '../api/client'

const TYPE_COLORS = {
  trend: 'bg-blue-100 text-blue-700',
  salary: 'bg-green-100 text-green-700',
  skill_gap: 'bg-orange-100 text-orange-700',
  recommendation: 'bg-purple-100 text-purple-700',
}

function Stat({ label, value }) {
  return (
    <div className="text-center">
      <p className="text-xl font-bold text-gray-900">{value}</p>
      <p className="text-xs text-gray-500">{label}</p>
    </div>
  )
}

export default function WeeklyInsights() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)

  useEffect(() => {
    let active = true
    client
      .get('/ai/weekly-insights')
      .then((res) => {
        if (active) setData(res.data.data)
      })
      .catch(() => {
        if (active) setError(true)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  if (loading) return <div className="animate-pulse h-48 bg-gray-100 rounded-xl" />
  if (error || !data)
    return (
      <div className="text-sm text-gray-500 bg-white border border-gray-200 rounded-xl p-5">
        Could not load insights
      </div>
    )

  return (
    <div className="bg-white border border-gray-200 rounded-xl p-5 space-y-4">
      <h3 className="text-lg font-semibold text-gray-900">Weekly Insights</h3>
      <p className="text-sm text-gray-600">{data.summary}</p>

      <div className="space-y-2">
        {(data.insights || []).map((ins, i) => (
          <div key={i} className="flex items-start gap-2">
            <span
              className={`text-xs px-2 py-0.5 rounded-full whitespace-nowrap ${
                TYPE_COLORS[ins.type] || 'bg-gray-100 text-gray-600'
              }`}
            >
              {ins.type}
            </span>
            <p className="text-sm text-gray-700">{ins.text}</p>
          </div>
        ))}
      </div>

      {(data.top_companies_hiring || []).length > 0 && (
        <div className="flex gap-2 flex-wrap">
          {data.top_companies_hiring.map((c, i) => (
            <span key={i} className="text-xs bg-gray-100 rounded-full px-3 py-1">
              {c}
            </span>
          ))}
        </div>
      )}

      <div className="grid grid-cols-3 gap-3 pt-3 border-t border-gray-100">
        <Stat label="Jobs this week" value={data.jobs_this_week} />
        <Stat label="Avg match score" value={data.avg_match_score} />
        <Stat label="High matches" value={data.high_match_count} />
      </div>
    </div>
  )
}
