import { useDroppable, useDraggable } from '@dnd-kit/core'
import ScoreBadge from './ScoreBadge'

function daysSince(dateStr) {
  if (!dateStr) return ''
  const diff = Math.floor((Date.now() - new Date(dateStr).getTime()) / 86400000)
  if (diff <= 0) return 'today'
  return `${diff}d ago`
}

function SavedJobCard({ item }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: item.id,
  })
  const style = transform
    ? { transform: `translate3d(${transform.x}px, ${transform.y}px, 0)` }
    : undefined
  const job = item.job

  return (
    <div
      ref={setNodeRef}
      style={style}
      {...listeners}
      {...attributes}
      className={`bg-white border border-gray-200 rounded-lg p-3 shadow-sm cursor-grab space-y-1 ${
        isDragging ? 'opacity-50' : ''
      }`}
    >
      <div className="flex items-center justify-between">
        {job?.match && <ScoreBadge score={job.match.score} />}
        <span className="text-xs text-gray-400">{daysSince(item.saved_at)}</span>
      </div>
      <p className="text-sm font-medium text-gray-900">{job?.title}</p>
      <p className="text-xs text-gray-500">{job?.company}</p>
      {item.notes && <p className="text-xs text-gray-400 italic">{item.notes}</p>}
    </div>
  )
}

export default function KanbanColumn({ title, status, jobs }) {
  const { setNodeRef, isOver } = useDroppable({ id: status })
  return (
    <div
      ref={setNodeRef}
      className={`flex-shrink-0 w-64 bg-gray-50 rounded-xl p-3 ${
        isOver ? 'ring-2 ring-indigo-400' : ''
      }`}
    >
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-semibold text-gray-700">{title}</h3>
        <span className="text-xs bg-gray-200 rounded-full px-2 py-0.5">{jobs.length}</span>
      </div>
      <div className="space-y-2 min-h-[60px]">
        {jobs.map((item) => (
          <SavedJobCard key={item.id} item={item} />
        ))}
      </div>
    </div>
  )
}
