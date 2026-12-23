import { useState, useEffect, useRef } from 'react'

export function useWebSocket(userId) {
  const [alerts, setAlerts] = useState([])
  const [unreadCount, setUnreadCount] = useState(0)
  const wsRef = useRef(null)

  useEffect(() => {
    if (!userId) return

    const connect = () => {
      const ws = new WebSocket(
        `${import.meta.env.VITE_WS_BASE_URL}/ws/alerts/${userId}`
      )
      wsRef.current = ws

      ws.onmessage = (event) => {
        const payload = JSON.parse(event.data)
        if (payload.type === 'new_match') {
          setAlerts(prev => [payload, ...prev])
          setUnreadCount(prev => prev + 1)
        }
      }

      ws.onclose = () => {
        // Reconnect after 5 seconds
        setTimeout(connect, 5000)
      }
    }

    connect()
    return () => {
      wsRef.current?.close()
    }
  }, [userId])

  const clearUnread = () => setUnreadCount(0)

  return { alerts, unreadCount, clearUnread }
}
