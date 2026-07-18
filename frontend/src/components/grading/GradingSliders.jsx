/**
 * ═══════════════════════════════════════════════════════
 * GradingSliders — All DaVinci-style color controls
 * ═══════════════════════════════════════════════════════
 */

import { useState } from 'react'

const SLIDER_DEFS = [
  // LIGHT GROUP
  { key: 'exposure', label: 'Exposure', min: -100, max: 100, group: 'Light' },
  { key: 'brightness', label: 'Brightness', min: -100, max: 100, group: 'Light' },
  { key: 'contrast', label: 'Contrast', min: -100, max: 100, group: 'Light' },
  { key: 'highlights', label: 'Highlight', min: -100, max: 100, group: 'Light' },
  { key: 'shadows', label: 'Shadow', min: -100, max: 100, group: 'Light' },
  { key: 'whites', label: 'White', min: -100, max: 100, group: 'Light' },
  { key: 'blacks', label: 'Black', min: -100, max: 100, group: 'Light' },

  // COLOR GROUP
  { key: 'temperature', label: 'Temperature', min: -100, max: 100, group: 'Color' },
  { key: 'tint', label: 'Tint', min: -100, max: 100, group: 'Color' },
  { key: 'vibrance', label: 'Vibrance', min: -100, max: 100, group: 'Color' },
  { key: 'saturation', label: 'Saturation', min: -100, max: 100, group: 'Color' },

  // ADJUST GROUP
  { key: 'sharpen', label: 'Sharpen', min: 0, max: 100, group: 'Adjust' },
  { key: 'midtone_detail', label: 'Clarity', min: -100, max: 100, group: 'Adjust' },

  // VIGNETTE GROUP
  { key: 'vignette', label: 'Amount', min: -100, max: 100, group: 'Vignette' },
  { key: 'vignette_size', label: 'Size', min: 0, max: 100, group: 'Vignette' },
  { key: 'vignette_roundness', label: 'Roundness', min: -100, max: 100, group: 'Vignette' },
  { key: 'vignette_feather', label: 'Feather', min: 0, max: 100, group: 'Vignette' },
  { key: 'vignette_expos', label: 'Exposure', min: -100, max: 100, group: 'Vignette' },
  { key: 'vignette_high', label: 'Highlight', min: 0, max: 100, group: 'Vignette' },
]

function CollapsibleGroup({ title, children, onReset, groupEnabled, onToggleGroup }) {
  const [isOpen, setIsOpen] = useState(true)
  return (
    <div className="slider-group">
      <div className="slider-group-header" onClick={() => setIsOpen(!isOpen)}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <label className="group-toggle" onClick={e => e.stopPropagation()}>
            <input
              type="checkbox"
              checked={groupEnabled !== false} // default true
              onChange={(e) => onToggleGroup(e.target.checked)}
            />
            <div className="group-toggle-track"></div>
          </label>
          <span className="group-title">{title}</span>
          <span className="group-arrow">{isOpen ? '▼' : '▶'}</span>
        </div>
        <button
          className="group-reset"
          onClick={e => { e.stopPropagation(); onReset(); }}
          title="Reset Group"
        >◇</button>
      </div>
      {isOpen && <div className="slider-group-content" style={{ opacity: groupEnabled !== false ? 1 : 0.4, pointerEvents: groupEnabled !== false ? 'auto' : 'none', transition: 'opacity 0.2s' }}>{children}</div>}
    </div>
  )
}

export default function GradingSliders({ params, onChange, label, filterKeys }) {
  const visibleSliders = filterKeys
    ? SLIDER_DEFS.filter(s => filterKeys.includes(s.key))
    : SLIDER_DEFS

  const handleChange = (key, value) => onChange({ ...params, [key]: Number(value) })

  const handleGroupReset = (groupName) => {
    const reset = {}
    visibleSliders.filter(s => s.group === groupName).forEach(s => { reset[s.key] = 0 })
    onChange({ ...params, ...reset })
  }

  const handleToggleGroup = (groupName, isEnabled) => {
    const stateKey = `group_${groupName.toLowerCase()}_enabled`
    onChange({ ...params, [stateKey]: isEnabled })
  }

  // Group the visible sliders
  const groups = visibleSliders.reduce((acc, s) => {
    if (!acc[s.group]) acc[s.group] = []
    acc[s.group].push(s)
    return acc
  }, {})

  return (
    <div className="grading-sliders">
      <div className="grading-sliders-header" style={{ marginBottom: 8 }}>
        <span className="grading-sliders-title">{label} </span>
      </div>

      {Object.entries(groups).map(([groupName, sliders]) => (
        <CollapsibleGroup
          key={groupName}
          title={groupName}
          onReset={() => handleGroupReset(groupName)}
          groupEnabled={params[`group_${groupName.toLowerCase()}_enabled`]}
          onToggleGroup={(v) => handleToggleGroup(groupName, v)}
        >
          {sliders.map(s => (
            <div className="grading-slider-row" key={s.key}>
              <span className="grading-slider-label">{s.label}</span>
              <input
                type="range"
                className="grading-slider-input"
                min={s.min} max={s.max} step={0.1}
                value={params[s.key] || 0}
                onChange={(e) => handleChange(s.key, e.target.value)}
              />
              <input
                type="number"
                className="grading-slider-value"
                style={{ background: 'transparent', border: 'none', outline: 'none', padding: 0 }}
                step={0.1}
                value={Number(params[s.key] || 0).toFixed(2)}
                onChange={(e) => handleChange(s.key, e.target.value)}
                onBlur={(e) => {
                  let val = parseFloat(e.target.value)
                  if (isNaN(val)) val = 0
                  val = Math.max(s.min, Math.min(s.max, val))
                  handleChange(s.key, val)
                }}
              />
              <button
                className="grading-slider-reset"
                onClick={() => handleChange(s.key, 0)}
                title="Reset"
              >◇</button>
            </div>
          ))}
        </CollapsibleGroup>
      ))}
    </div>
  )
}
