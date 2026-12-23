import { useEffect, useState } from 'react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ResponsiveContainer,
} from 'recharts'
import { getSources, getJobs } from '../api/jobs'
import Navbar from '../components/Navbar'

const LABEL = {
  adzuna: 'Adzuna',
  remoteok: 'RemoteOK',
  remotive: 'Remotive',
  arbeitnow: 'Arbeitnow',
  jobicy: 'Jobicy',
  themuse: 'The Muse',
  hn_hiring: 'HN Hiring',
  indeed: 'Indeed',
  wellfound: 'Wellfound',
}

function StatCard({ label, value, icon }) {
  return (
    <div className="bg-white border border-gray-200 rounded-2xl p-5 shadow-sm animate-fade-in-up">
      <div className="text-2xl">{icon}</div>
      <p className="text-3xl font-bold text-gray-900 mt-2">{value ?? '—'}</p>
      <p className="text-sm text-gray-500">{label}</p>
    </div>
  )
}

export default function Dashboard() {
  const [sources, setSources] = useState([])
  const [total, setTotal] = useState(null)
  const [remote, setRemote] = useState(null)

  useEffect(() => {
    getSources().then((r) => setSources(r.data.data)).catch(() => {})
    getJobs({ page: 1, page_size: 1 }).then((r) => setTotal(r.data.meta.total)).catch(() => {})
    getJobs({ page: 1, page_size: 1, remote_only: true })
      .then((r) => setRemote(r.data.meta.total))
      .catch(() => {})
  }, [])

  const chartData = sources.map((s) => ({ name: LABEL[s.source] || s.source, jobs: s.count }))

  return (
    <div className="min-h-screen bg-gradient-to-b from-indigo-50/40 to-gray-50">
      <Navbar />
      <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
        <h1 className="text-3xl font-bold text-gray-900">Dashboard</h1>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <StatCard label="Total jobs" value={total} icon="🗂️" />
          <StatCard label="Remote jobs" value={remote} icon="🌍" />
          <StatCard label="Sources active" value={sources.length || null} icon="📡" />
          <StatCard
            label="On-site / hybrid"
            value={total != null && remote != null ? total - remote : null}
            icon="🏢"
          />
        </div>

        <div className="bg-white border border-gray-200 rounded-2xl p-5 shadow-sm">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Open jobs by source</h2>
          <div style={{ width: '100%', height: 300 }}>
            <ResponsiveContainer>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
                <XAxis dataKey="name" fontSize={12} />
                <YAxis allowDecimals={false} fontSize={12} />
                <Tooltip />
                <Bar dataKey="jobs" fill="#4f46e5" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  )
}
