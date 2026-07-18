/**
 * ═══════════════════════════════════════════════════════
 * Sam3PointsOverlay — Render green/red dots on video for SAM3 clicks
 * ═══════════════════════════════════════════════════════
 */
export default function Sam3PointsOverlay({ points, videoRect, videoNaturalW, videoNaturalH }) {
  if (!points || points.length === 0 || !videoRect) return null
  const scaleX = videoRect.width / (videoNaturalW || 1)
  const scaleY = videoRect.height / (videoNaturalH || 1)

  return (
    <div style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', pointerEvents: 'none', zIndex: 15 }}>
      {points.map((p, i) => {
        const x = p[0] * scaleX
        const y = p[1] * scaleY
        const isFg = p[2] === 1
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: x - 5,
              top: y - 5,
              width: 10,
              height: 10,
              borderRadius: '50%',
              background: isFg ? 'rgba(0,255,136,0.8)' : 'rgba(255,82,82,0.8)',
              border: `2px solid ${isFg ? '#00ff88' : '#ff5252'}`,
              boxShadow: `0 0 6px ${isFg ? 'rgba(0,255,136,0.5)' : 'rgba(255,82,82,0.5)'}`,
            }}
          />
        )
      })}
    </div>
  )
}
