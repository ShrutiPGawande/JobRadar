import { useState, useRef, useEffect } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useWebSocket } from '../hooks/useWebSocket'
import { markRead } from '../api/alerts'
import ScoreBadge from './ScoreBadge'

export default function NotificationBell() {
  const { user } = useAuth()
  const { alerts, unreadCount, clearUnread } = useWebSocket(user?.id)
  const [open, setOpen] = useState(false)
  const ref = useRef(null)

  // Close the dropdown on any click outside of it.
  useEffect(() => {
    const handler = (e) => {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false)
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  const handleMarkAll = async () => {
    try {
      await markRead({ all: true })
    } catch {
      /* non-fatal */
    }
    clearUnread()
  }

  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen((o) => !o)} className="relative text-xl leading-none">
        <span role="img" aria-label="notifications">🔔</span>
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 bg-red-500 text-white text-xs rounded-full px-1.5 min-w-[1.1rem] text-center">
            {unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 bg-white border border-gray-200 rounded-xl shadow-lg z-20">
          <div className="flex items-center justify-between p-3 border-b border-gray-100">
            <span className="font-medium text-sm">Notifications</span>
            <button onClick={handleMarkAll} className="text-xs text-indigo-600 hover:underline">
              Mark all read
            </button>
          </div>
          <div className="max-h-80 overflow-y-auto">
            {alerts.length === 0 ? (
              <p className="p-4 text-sm text-gray-500">No new alerts.</p>
            ) : (
              alerts.slice(0, 5).map((a) => (
                <div
                  key={a.alert_id}
                  className="p-3 border-b border-gray-100 last:border-0 flex flex-col gap-1"
                >
                  <div className="flex items-center gap-2">
                    <ScoreBadge score={a.score} />
                    <span className="text-xs text-gray-400">just now</span>
                  </div>
                  <p className="text-sm font-medium text-gray-900">{a.job?.title}</p>
                  <p className="text-xs text-gray-500">{a.job?.company}</p>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  )
}
