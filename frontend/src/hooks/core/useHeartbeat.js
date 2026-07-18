// ═══════════════════════════════════════════════════════════
// useHeartbeat.js — WebSocket Auto-Shutdown Hook
// Maintains a Socket.IO connection to the backend.
// When all tabs close, backend detects disconnect & shuts down.
// ═══════════════════════════════════════════════════════════

import { useEffect, useRef } from 'react'
import { io } from 'socket.io-client'

const WS_URL = 'http://127.0.0.1:5050'
const PING_INTERVAL = 5000 // ms

export default function useHeartbeat() {
  const socketRef = useRef(null)

  useEffect(() => {
    // Connect to backend via Socket.IO
    const socket = io(WS_URL, {
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionDelay: 1000,
      reconnectionAttempts: Infinity,
    })
    socketRef.current = socket

    socket.on('connect', () => {
      console.log('[Heartbeat] Connected to server')
    })

    socket.on('disconnect', (reason) => {
      console.log(`[Heartbeat] Disconnected: ${reason}`)
    })

    // Periodic heartbeat ping
    const pingId = setInterval(() => {
      if (socket.connected) {
        socket.emit('ws-ping')
      }
    }, PING_INTERVAL)

    // Cleanup on unmount (tab close / navigation)
    return () => {
      clearInterval(pingId)
      socket.disconnect()
      socketRef.current = null
    }
  }, [])
}
