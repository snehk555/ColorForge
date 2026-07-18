/**
 * ═══════════════════════════════════════════════════════
 * LiftGammaGainWheels — 3-Way Color Wheel (DaVinci Signature)
 * ═══════════════════════════════════════════════════════
 * Three mini wheels: Shadows (Lift), Midtones (Gamma), Highlights (Gain)
 * Each wheel shifts a/b in OKLab for its tonal range
 */
import { useRef, useCallback } from 'react'

function MiniWheel({ label, icon, valueA, valueB, onChange, color }) {
  const canvasRef = useRef(null)
  const size = 80
  const center = size / 2

  const handleClick = useCallback((e) => {
    const rect = e.target.getBoundingClientRect()
    const x = (e.clientX - rect.left - center) / center  // -1 to 1
    const y = -(e.clientY - rect.top - center) / center   // -1 to 1, inverted
    onChange({ a: Math.round(x * 40) / 100, b: Math.round(y * 40) / 100 })
  }, [onChange, center])

  const dotX = center + (valueA || 0) * center * 2.5
  const dotY = center - (valueB || 0) * center * 2.5

  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 2 }}>
      <span style={{ fontSize: 8, color: 'var(--dim)', textTransform: 'uppercase', letterSpacing: 0.5 }}>{icon} {label}</span>
      <div
        style={{
          width: size, height: size, borderRadius: '50%',
          background: 'radial-gradient(circle, rgba(255,255,255,0.06) 0%, rgba(0,0,0,0.3) 100%)',
          border: `1px solid ${color}22`, cursor: 'crosshair', position: 'relative',
        }}
        onClick={handleClick}
      >
        {/* Center crosshair */}
        <div style={{ position: 'absolute', left: center - 0.5, top: 8, width: 1, height: size - 16, background: 'rgba(255,255,255,0.08)' }} />
        <div style={{ position: 'absolute', top: center - 0.5, left: 8, width: size - 16, height: 1, background: 'rgba(255,255,255,0.08)' }} />
        {/* Current position dot */}
        <div style={{
          position: 'absolute', left: dotX - 4, top: dotY - 4, width: 8, height: 8,
          borderRadius: '50%', background: color, border: '1px solid rgba(255,255,255,0.4)',
          boxShadow: `0 0 6px ${color}88`, transition: 'all 0.1s',
        }} />
      </div>
      <span style={{ fontSize: 7, color: 'var(--dim)', fontFamily: 'monospace' }}>
        a:{(valueA || 0).toFixed(2)} b:{(valueB || 0).toFixed(2)}
      </span>
      <button
        onClick={() => onChange({ a: 0, b: 0 })}
        style={{ fontSize: 8, background: 'none', border: '1px solid var(--border)', borderRadius: 3, color: 'var(--dim)', cursor: 'pointer', padding: '1px 4px' }}
      >Reset</button>
    </div>
  )
}

export default function LiftGammaGainWheels({ lift, gamma, gain, onLiftChange, onGammaChange, onGainChange }) {
  return (
    <div style={{ display: 'flex', gap: 12, justifyContent: 'center', padding: '4px 0' }}>
      <MiniWheel label="Shadows" icon="🌙" valueA={lift?.a} valueB={lift?.b} onChange={onLiftChange} color="#38bdf8" />
      <MiniWheel label="Midtones" icon="☀️" valueA={gamma?.a} valueB={gamma?.b} onChange={onGammaChange} color="#f59e0b" />
      <MiniWheel label="Highlights" icon="✨" valueA={gain?.a} valueB={gain?.b} onChange={onGainChange} color="#e879f9" />
    </div>
  )
}
