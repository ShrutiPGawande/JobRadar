import { useEffect, useState } from 'react'
import { DndContext } from '@dnd-kit/core'
import { getSaved, updateStatus } from '../api/saved'
import Navbar from '../components/Navbar'
import KanbanColumn from '../components/KanbanColumn'

const COLUMNS = [
  ['saved', 'Saved'],
  ['applied', 'Applied'],
  ['interview', 'Interview'],
  ['offer', 'Offer'],
  ['rejected', 'Rejected'],
]

const EMPTY = { saved: [], applied: [], interview: [], offer: [], rejected: [] }

export default function Saved() {
  const [groups, setGroups] = useState(EMPTY)
  const [loading, setLoading] = useState(true)

  const load = () => {
    getSaved()
      .then((res) => setGroups({ ...EMPTY, ...res.data.data }))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    load()
  }, [])

  const onDragEnd = async (event) => {
    const savedJobId = event.active?.id
    const targetStatus = event.over?.id
    if (!savedJobId || !targetStatus) return
    // No-op if dropped back into its current column.
    const current = Object.entries(groups).find(([, items]) =>
      items.some((i) => i.id === savedJobId)
    )?.[0]
    if (current === targetStatus) return
    try {
      await updateStatus(savedJobId, { status: targetStatus })
      load()
    } catch {
      /* refetch keeps UI consistent on failure */
      load()
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <div className="max-w-7xl mx-auto px-4 py-6">
        <h1 className="text-2xl font-bold text-gray-900 mb-4">Saved Jobs</h1>
        {loading ? (
          <p className="text-gray-500">Loading…</p>
        ) : (
          <DndContext onDragEnd={onDragEnd}>
            <div className="flex gap-4 overflow-x-auto pb-4">
              {COLUMNS.map(([status, title]) => (
                <KanbanColumn
                  key={status}
                  status={status}
                  title={title}
                  jobs={groups[status] || []}
                />
              ))}
            </div>
          </DndContext>
        )}
      </div>
    </div>
  )
}
