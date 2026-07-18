/**
 * ═══════════════════════════════════════════════════════
 * ColorWheel — Visual hue/saturation picker
 * ═══════════════════════════════════════════════════════
 * Interactive drag-to-shift color wheel (DaVinci style)
 */
import { useRef, useCallback } from 'react'

export default function ColorWheel({ hueShift, saturation, onChange, size = 120 }) {
  const canvasRef = useRef(null)
  const dragging = useRef(false)
  const center = size / 2
  const radius = size / 2 - 8

  const drawWheel = useCallback((ctx) => {
    // Draw color wheel
    for (let angle = 0; angle < 360; angle++) {
      const startAngle = (angle - 0.5) * Math.PI / 180
      const endAngle = (angle + 0.5) * Math.PI / 180
      ctx.beginPath()
      ctx.moveTo(center, center)
      ctx.arc(center, center, radius, startAngle, endAngle)
      ctx.closePath()
      ctx.fillStyle = `hsl(${angle}, 70%, 50%)`
      ctx.fill()
    }

    // Center circle (neutral zone)
    ctx.beginPath()
    ctx.arc(center, center, radius * 0.25, 0, Math.PI * 2)
    ctx.fillStyle = 'rgba(30,30,30,0.85)'
    ctx.fill()
    ctx.strokeStyle = 'rgba(255,255,255,0.3)'
    ctx.lineWidth = 1
    ctx.stroke()

    // Indicator dot (current hue/sat position)
    const hueRad = (hueShift || 0) * Math.PI / 180
    const satNorm = Math.min(Math.abs(saturation || 0) / 100, 1.0)
    const dotR = radius * 0.25 + satNorm * radius * 0.7
    const dotX = center + Math.cos(hueRad) * dotR
    const dotY = center + Math.sin(hueRad) * dotR

    ctx.beginPath()
    ctx.arc(dotX, dotY, 5, 0, Math.PI * 2)
    ctx.fillStyle = '#fff'
    ctx.fill()
    ctx.strokeStyle = '#000'
    ctx.lineWidth = 2
    ctx.stroke()
  }, [hueShift, saturation, center, radius])

  // Redraw on mount / change
  const canvasCallback = useCallback((node) => {
    if (node) {
      canvasRef.current = node
      const ctx = node.getContext('2d')
      ctx.clearRect(0, 0, size, size)
      drawWheel(ctx)
    }
  }, [drawWheel, size])

  const handlePointer = useCallback((e) => {
    const rect = canvasRef.current?.getBoundingClientRect()
    if (!rect) return
    const x = e.clientX - rect.left - center
    const y = e.clientY - rect.top - center
    const angle = Math.atan2(y, x) * 180 / Math.PI
    const dist = Math.sqrt(x * x + y * y) / radius
    const newSat = Math.min(dist, 1.0) * 100
    onChange({ hue_shift: Math.round(angle), saturation: Math.round(newSat) })
  }, [center, radius, onChange])

  return (
    <div className="color-wheel-container">
      <canvas
        ref={canvasCallback}
        width={size}
        height={size}
        className="color-wheel-canvas"
        onMouseDown={(e) => { dragging.current = true; handlePointer(e) }}
        onMouseMove={(e) => { if (dragging.current) handlePointer(e) }}
        onMouseUp={() => { dragging.current = false }}
        onMouseLeave={() => { dragging.current = false }}
      />
      <div className="color-wheel-labels">
        <span>H: {hueShift || 0}°</span>
        <span>S: {saturation || 0}</span>
      </div>
    </div>
  )
}
