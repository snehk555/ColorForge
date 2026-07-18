/**
 * ═══════════════════════════════════════════════════════
 * CurvesGraph — Interactive SVG curves editor with Live Histogram!
 * ═══════════════════════════════════════════════════════
 * DaVinci/Filmora style smooth S-curves using Monotone Cubic Splines.
 * Background features a real-time RGB/Luma histogram from WebGL.
 */
import { useState, useCallback, useRef, useEffect, useMemo } from 'react'
import { createMonotoneCubicSpline } from '../../utils/math/spline'

const CHANNELS = [
  { id: 'master', label: 'Y', color: '#ffffff', strokeColor: 'rgba(255,255,255,0.8)' },
  { id: 'red', label: 'R', color: '#ff5252', strokeColor: 'rgba(255,82,82,0.9)' },
  { id: 'green', label: 'G', color: '#00ff88', strokeColor: 'rgba(0,255,136,0.9)' },
  { id: 'blue', label: 'B', color: '#38bdf8', strokeColor: 'rgba(56,189,248,0.9)' },
]

const DEFAULT_POINTS = [[0, 0], [0.25, 0.25], [0.5, 0.5], [0.75, 0.75], [1, 1]]
const W = 200
const H = 200

export default function CurvesGraph({ curvesData, onChange }) {
  const [activeChannel, setActiveChannel] = useState('master')
  const [dragging, setDragging] = useState(null)
  const svgRef = useRef(null)
  const histCanvasRef = useRef(null)

  const curves = curvesData || {}
  const points = curves[activeChannel] || [...DEFAULT_POINTS]

  // Convert exact SVG click location to 0..1 scale
  const svgToNorm = useCallback((clientX, clientY) => {
    const rect = svgRef.current.getBoundingClientRect()
    const x = Math.max(0, Math.min(1, (clientX - rect.left) / W))
    const y = Math.max(0, Math.min(1, 1 - (clientY - rect.top) / H))
    return [Math.round(x * 100) / 100, Math.round(y * 100) / 100]
  }, [])

  // Drag Handlers
  const handleMouseDown = useCallback((e, idx) => {
    e.preventDefault()
    if (idx === 0 || idx === points.length - 1) return // endpoints static
    setDragging(idx)
  }, [points])

  const handleMouseMove = useCallback((e) => {
    if (dragging === null) return
    const [x, y] = svgToNorm(e.clientX, e.clientY)
    const newPts = [...points]

    // Bounds check to stop points crossing each other horizontally
    const minX = dragging > 0 ? newPts[dragging - 1][0] + 0.01 : 0
    const maxX = dragging < newPts.length - 1 ? newPts[dragging + 1][0] - 0.01 : 1
    newPts[dragging] = [Math.max(minX, Math.min(maxX, x)), y]

    onChange({ ...curves, [activeChannel]: newPts })
  }, [dragging, points, svgToNorm, onChange, curves, activeChannel])

  const handleMouseUp = useCallback(() => setDragging(null), [])

  const handleDoubleClick = useCallback((e) => {
    const [x, y] = svgToNorm(e.clientX, e.clientY)
    const newPts = [...points, [x, y]].sort((a, b) => a[0] - b[0])
    onChange({ ...curves, [activeChannel]: newPts })
  }, [points, svgToNorm, onChange, curves, activeChannel])

  const handleReset = useCallback(() => {
    onChange({ ...curves, [activeChannel]: [...DEFAULT_POINTS] })
  }, [onChange, curves, activeChannel])

  // ==========================================
  // Generate Smooth Spline SVG Path (100 steps)
  // ==========================================
  const pathD = useMemo(() => {
    if (points.length < 2) return ''
    const xs = points.map(p => p[0])
    const ys = points.map(p => p[1])
    const interpolate = createMonotoneCubicSpline(xs, ys)

    let d = ''
    const STEPS = 100
    for (let i = 0; i <= STEPS; i++) {
      const x = i / STEPS
      const y = interpolate(x)
      const px = x * W
      const py = (1 - y) * H
      d += i === 0 ? `M ${px} ${py} ` : `L ${px} ${py} `
    }
    return d
  }, [points])

  // ==========================================
  // Live Histogram Computation
  // ==========================================
  useEffect(() => {
    const histCanvas = histCanvasRef.current
    if (!histCanvas) return

    const ctx = histCanvas.getContext('2d')
    let rafId = null

    // Tiny 64x64 canvas dedicated just to reading pixels fast
    const readCanvas = document.createElement('canvas')
    readCanvas.width = 64
    readCanvas.height = 64
    const rtCtx = readCanvas.getContext('2d', { willReadFrequently: true })

    const drawHistogram = () => {
      // Find the active WebGL preview canvas
      // Use the WebGL grading canvas as the source — it has the actual graded video
      const previewCanvas = document.getElementById('webgl-grade-canvas') || document.getElementById('preview-canvas')
      if (previewCanvas) {
        try {
          // Draw preview down to 64x64 for super fast processing
          rtCtx.drawImage(previewCanvas, 0, 0, 64, 64)
          const imgData = rtCtx.getImageData(0, 0, 64, 64).data

          const bins = 256
          const binsObj = { r: new Int32Array(bins), g: new Int32Array(bins), b: new Int32Array(bins), l: new Int32Array(bins) }

          let maxCount = 1 // Prevent div/0

          // Calculate Histogram
          for (let i = 0; i < imgData.length; i += 4) {
            const r = imgData[i]
            const g = imgData[i + 1]
            const b = imgData[i + 2]

            // Perceived luminance formula (fast approx)
            const lum = Math.round(0.299 * r + 0.587 * g + 0.114 * b)

            binsObj.r[r]++
            binsObj.g[g]++
            binsObj.b[b]++
            binsObj.l[Math.min(255, lum)]++

            maxCount = Math.max(maxCount, binsObj.r[r], binsObj.g[g], binsObj.b[b], binsObj.l[Math.min(255, lum)])
          }

          // Clear history
          ctx.clearRect(0, 0, W, H)

          // Draw the requested histogram overlapping
          const pWidth = W / bins

          CHANNELS.forEach(channel => {
            // Draw Master(Luma), then draw the active color channel 
            // OR if active is master, draw all colors (rgb composite).
            // Let's mimic DaVinci / Filmora: Display Master (white) always behind, 
            // and the specific color we are editing in front.
            // If Master is active, we display White over RGB.

            let showThis = false
            if (activeChannel === 'master') showThis = true // show all
            if (activeChannel !== 'master' && (channel.id === 'master' || channel.id === activeChannel)) showThis = true

            if (!showThis) return

            const binKey = channel.id === 'master' ? 'l' : channel.label.toLowerCase()
            const binData = binsObj[binKey]

            ctx.beginPath()
            for (let i = 0; i < bins; i++) {
              // Log scale helps visualize small peaks without blowing out big peaks
              const val = Math.log1p(binData[i]) / Math.log1p(maxCount)
              const y = H - (val * H * 0.95) // Max height 95%

              if (i === 0) {
                ctx.moveTo(i * pWidth, y)
              } else {
                ctx.lineTo(i * pWidth, y)
              }
            }

            ctx.strokeStyle = channel.strokeColor
            ctx.lineWidth = 1.2
            ctx.stroke()
          })

        } catch (e) {
          // Probably tainted canvas or no image yet
        }
      }
      rafId = requestAnimationFrame(drawHistogram)
    }

    drawHistogram()
    return () => cancelAnimationFrame(rafId)
  }, [activeChannel])

  const channelInfo = CHANNELS.find(c => c.id === activeChannel) || CHANNELS[0]

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, width: '100%', alignItems: 'center' }}>
      {/* Channel tabs — Filmora Style Round Buttons */}
      <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-start', width: W, paddingBottom: 4 }}>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          {CHANNELS.map(ch => (
            <button
              key={ch.id}
              onClick={() => setActiveChannel(ch.id)}
              style={{
                width: 22, height: 22, borderRadius: '50%',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontSize: 10, fontWeight: 700,
                border: activeChannel === ch.id ? `2px solid ${ch.color}` : '1px solid var(--border)',
                background: activeChannel === ch.id ? ch.color : 'transparent',
                color: activeChannel === ch.id ? (ch.id === 'master' ? '#000' : '#fff') : 'var(--dim)',
                cursor: 'pointer', fontFamily: 'inherit', transition: 'all 0.1s ease',
                padding: 0
              }}
            >
              {ch.label}
            </button>
          ))}
        </div>

        <div style={{ flex: 1 }} />

        <button onClick={handleReset} style={{ fontSize: 12, border: 'none', background: 'none', color: 'var(--dim)', cursor: 'pointer', padding: 4 }} title="Reset Curve">
          <i className="ri-refresh-line"></i>
        </button>
      </div>

      {/* SVG Graph + Background Canvas Container */}
      <div style={{ position: 'relative', width: W, height: H, marginTop: 4 }}>

        {/* Background Canvas (Live Histogram) */}
        <canvas
          ref={histCanvasRef}
          width={W}
          height={H}
          style={{
            position: 'absolute', top: 0, left: 0,
            background: '#1e1e24',
            borderRadius: 4, pointerEvents: 'none'
          }}
        />

        {/* Foreground SVG (Interactive Grid & Curve) */}
        <svg
          ref={svgRef}
          width={W} height={H}
          style={{ position: 'absolute', top: 0, left: 0, borderRadius: 4, border: '1px solid rgba(255,255,255,0.1)', cursor: dragging !== null ? 'grabbing' : 'crosshair' }}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onMouseLeave={handleMouseUp}
          onDoubleClick={handleDoubleClick}
        >
          {/* Grid */}
          {[0.25, 0.5, 0.75].map(v => (
            <g key={v}>
              <line x1={v * W} y1={0} x2={v * W} y2={H} stroke="rgba(255,255,255,0.06)" />
              <line x1={0} y1={v * H} x2={W} y2={v * H} stroke="rgba(255,255,255,0.06)" />
            </g>
          ))}
          {/* Diagonal reference */}
          <line x1={0} y1={H} x2={W} y2={0} stroke="rgba(255,255,255,0.04)" strokeWidth={1} />

          {/* Smooth Curve path generated from Splines */}
          <path d={pathD} fill="none" stroke={channelInfo.color} strokeWidth={2} style={{ filter: `drop-shadow(0px 0px 3px ${channelInfo.color}60)` }} />

          {/* Control points */}
          {points.map((p, i) => (
            <circle
              key={i}
              cx={p[0] * W}
              cy={(1 - p[1]) * H}
              r={i === 0 || i === points.length - 1 ? 3 : 4}
              fill={i === 0 || i === points.length - 1 ? '#888' : '#fff'}
              stroke={i === 0 || i === points.length - 1 ? 'none' : channelInfo.color}
              strokeWidth={i === 0 || i === points.length - 1 ? 0 : 2}
              style={{ cursor: (i === 0 || i === points.length - 1) ? 'default' : 'grab' }}
              onMouseDown={(e) => handleMouseDown(e, i)}
            />
          ))}
        </svg>
      </div>

      <span style={{ fontSize: 9, color: 'var(--dim)', textAlign: 'center', marginTop: 4 }}>
        Double-click to add • Drag to curve
      </span>
    </div>
  )
}
