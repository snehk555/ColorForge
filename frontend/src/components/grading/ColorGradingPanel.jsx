/**
 * ═══════════════════════════════════════════════════════
 * ColorGradingPanel — Filmora-style Tabs: Basic | HSL | Curves | Color Wheels | Mask
 * Each tool tab has a layer sub-selector (Subject / BG / Global)
 * ═══════════════════════════════════════════════════════
 */
import { useState, useCallback } from 'react'
import MaskControls from './MaskControls'
import GradingSliders from './GradingSliders'
import ColorWheel from './ColorWheel'
import LiftGammaGainWheels from './LiftGammaGainWheels'
import CurvesGraph from './CurvesGraph'
import GradingPresets from './GradingPresets'

const TOOL_TABS = [
  { id: 'basic', label: 'Basic', icon: '☀️', color: '#38bdf8' },
  { id: 'hsl', label: 'HSL', icon: '🎨', color: '#00ff88' },
  { id: 'curves', label: 'Curves', icon: '📈', color: '#e879f9' },
  { id: 'wheels', label: 'Color Wheels', icon: '🎡', color: '#f59e0b' },
  { id: 'mask', label: 'Mask', icon: '🎭', color: '#a78bfa' },
]

const LAYERS = [
  { id: 'fg', label: '👤 Subject', color: '#00ff88' },
  { id: 'bg', label: '🏞️ BG', color: '#a78bfa' },
  { id: 'global', label: '🌐 Global', color: '#f59e0b' },
]

// Basic tab: primary adjustment sliders
const BASIC_SLIDERS = [
  'exposure', 'brightness', 'contrast', 'highlights', 'shadows', 'whites', 'blacks',
  'temperature', 'tint', 'vibrance', 'saturation',
  'sharpen', 'midtone_detail',
  'vignette', 'vignette_size', 'vignette_roundness', 'vignette_feather', 'vignette_expos', 'vignette_high'
]

// HSL Target Colors (Filmora style)
const HSL_COLORS = [
  { id: 'red', hex: '#ef4444' },
  { id: 'orange', hex: '#f97316' },
  { id: 'yellow', hex: '#eab308' },
  { id: 'green', hex: '#22c55e' },
  { id: 'cyan', hex: '#06b6d4' },
  { id: 'blue', hex: '#3b82f6' },
  { id: 'purple', hex: '#a855f7' },
  { id: 'magenta', hex: '#ec4899' },
]

export default function ColorGradingPanel({
  // Mask
  maskMode, setMaskMode,
  yoloModel, setYoloModel,
  classFilter, setClassFilter,
  sam3TextPrompt, setSam3TextPrompt,
  onGenerateMask, maskLoading, hasMask, onClearMask,
  sam3Points, onClearSam3Points,
  // Grading
  fgParams, setFgParams,
  bgParams, setBgParams,
  globalParams, setGlobalParams,
  // Curves
  curvesData, setCurvesData,
}) {
  const [activeTab, setActiveTab] = useState('basic')
  const [activeLayer, setActiveLayer] = useState('global')
  const [activeHslColor, setActiveHslColor] = useState('red')

  // Get params/setter for active layer
  const getLayerState = useCallback(() => {
    if (activeLayer === 'fg') return { params: fgParams, setParams: setFgParams }
    if (activeLayer === 'bg') return { params: bgParams, setParams: setBgParams }
    return { params: globalParams, setParams: setGlobalParams }
  }, [activeLayer, fgParams, setFgParams, bgParams, setBgParams, globalParams, setGlobalParams])

  const handlePresetApply = (presetParams) => {
    setGlobalParams(prev => ({ ...prev, ...presetParams }))
    setActiveLayer('global')
    setActiveTab('basic')
  }

  // ── Layer sub-selector (shown inside Basic/HSL/Wheels tabs) ──
  const LayerSelector = () => (
    <div className="grading-layer-selector">
      {LAYERS.map(layer => (
        <button
          key={layer.id}
          className={`grading-layer-btn${activeLayer === layer.id ? ' active' : ''}`}
          onClick={() => setActiveLayer(layer.id)}
          style={{ '--layer-color': layer.color }}
        >
          {layer.label}
        </button>
      ))}
    </div>
  )

  const { params, setParams } = getLayerState()

  return (
    <div className="grading-panel">
      {/* Presets strip */}
      <div style={{ padding: '2px 8px', borderBottom: '1px solid var(--border)' }}>
        <GradingPresets onApply={handlePresetApply} />
      </div>

      {/* ── Tool Tab Bar (Filmora-style) ── */}
      <div className="grading-tabs">
        {TOOL_TABS.map(tab => (
          <button
            key={tab.id}
            className={`grading-tab${activeTab === tab.id ? ' active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
            style={{ '--tab-color': tab.color }}
          >
            {tab.label}
          </button>
        ))}
        <div className="grading-tab-spacer" />
      </div>

      {/* ── Tab Content ── */}
      <div className="grading-tab-content">

        {/* ═══ BASIC TAB ═══ */}
        {activeTab === 'basic' && (
          <div>
            <LayerSelector />
            <GradingSliders
              params={params}
              onChange={setParams}
              label={LAYERS.find(l => l.id === activeLayer)?.label || 'Global'}
              filterKeys={BASIC_SLIDERS}
            />
          </div>
        )}

        {/* ═══ HSL TAB ═══ */}
        {activeTab === 'hsl' && (
          <div>
            <LayerSelector />
            <div className="slider-group" style={{ marginTop: 8 }}>
              <div className="slider-group-header">
                <span className="group-title">HSL — {LAYERS.find(l => l.id === activeLayer)?.label || 'Global'}</span>
              </div>
              <div className="slider-group-content">
                {/* 8-Color Selection Dots */}
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 16 }}>
                  {HSL_COLORS.map(color => (
                    <button
                      key={color.id}
                      onClick={() => setActiveHslColor(color.id)}
                      style={{
                        width: 24,
                        height: 24,
                        borderRadius: '50%',
                        backgroundColor: color.hex,
                        border: activeHslColor === color.id ? '2px solid white' : '2px solid transparent',
                        outline: activeHslColor === color.id ? `2px solid ${color.hex}` : 'none',
                        cursor: 'pointer',
                        padding: 0
                      }}
                      title={color.id}
                    />
                  ))}
                </div>

                {/* Sliders for the currently selected color */}
                <div className="grading-slider-row">
                  <span className="grading-slider-label">Hue</span>
                  <input type="range" className="grading-slider-input" min="-180" max="180" step="1"
                    value={params[`hsl_${activeHslColor}_num_h`] || 0}
                    onChange={(e) => setParams({ ...params, [`hsl_${activeHslColor}_num_h`]: Number(e.target.value) })}
                  />
                  <span className="grading-slider-value">{(params[`hsl_${activeHslColor}_num_h`] || 0).toFixed(2)}</span>
                  <button className="grading-slider-reset" onClick={() => setParams({ ...params, [`hsl_${activeHslColor}_num_h`]: 0 })}>◇</button>
                </div>
                <div className="grading-slider-row">
                  <span className="grading-slider-label">Saturation</span>
                  <input type="range" className="grading-slider-input" min="-100" max="100" step="1"
                    value={params[`hsl_${activeHslColor}_num_s`] || 0}
                    onChange={(e) => setParams({ ...params, [`hsl_${activeHslColor}_num_s`]: Number(e.target.value) })}
                  />
                  <span className="grading-slider-value">{(params[`hsl_${activeHslColor}_num_s`] || 0).toFixed(2)}</span>
                  <button className="grading-slider-reset" onClick={() => setParams({ ...params, [`hsl_${activeHslColor}_num_s`]: 0 })}>◇</button>
                </div>
                <div className="grading-slider-row">
                  <span className="grading-slider-label">Luminance</span>
                  <input type="range" className="grading-slider-input" min="-100" max="100" step="1"
                    value={params[`hsl_${activeHslColor}_num_l`] || 0}
                    onChange={(e) => setParams({ ...params, [`hsl_${activeHslColor}_num_l`]: Number(e.target.value) })}
                  />
                  <span className="grading-slider-value">{(params[`hsl_${activeHslColor}_num_l`] || 0).toFixed(2)}</span>
                  <button className="grading-slider-reset" onClick={() => setParams({ ...params, [`hsl_${activeHslColor}_num_l`]: 0 })}>◇</button>
                </div>
              </div>
            </div>
            {/* Global Hue/Color Boost controls optionally below */}
            <GradingSliders
              params={params}
              onChange={setParams}
              label={""}
              filterKeys={['hue_shift', 'color_boost']}
            />
          </div>
        )}

        {/* ═══ CURVES TAB ═══ */}
        {activeTab === 'curves' && (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8 }}>
            <span className="grading-sliders-title">📈 Custom Curves</span>
            <CurvesGraph curvesData={curvesData} onChange={setCurvesData} />
          </div>
        )}

        {/* ═══ COLOR WHEELS TAB ═══ */}
        {activeTab === 'wheels' && (
          <div>
            <LayerSelector />
            <div style={{ marginTop: 6 }}>
              <span className="grading-sliders-title" style={{ display: 'block', textAlign: 'center', marginBottom: 8 }}>
                🎡 Lift · Gamma · Gain — {LAYERS.find(l => l.id === activeLayer)?.label || 'Global'}
              </span>
              <LiftGammaGainWheels
                lift={params.lift || { a: 0, b: 0 }}
                gamma={params.gamma_wheel || { a: 0, b: 0 }}
                gain={params.gain || { a: 0, b: 0 }}
                onLiftChange={(v) => setParams({ ...params, lift: v })}
                onGammaChange={(v) => setParams({ ...params, gamma_wheel: v })}
                onGainChange={(v) => setParams({ ...params, gain: v })}
              />
            </div>
          </div>
        )}

        {/* ═══ MASK TAB ═══ */}
        {activeTab === 'mask' && (
          <MaskControls
            maskMode={maskMode} setMaskMode={setMaskMode}
            yoloModel={yoloModel} setYoloModel={setYoloModel}
            classFilter={classFilter} setClassFilter={setClassFilter}
            sam3TextPrompt={sam3TextPrompt} setSam3TextPrompt={setSam3TextPrompt}
            onGenerateMask={onGenerateMask}
            maskLoading={maskLoading} hasMask={hasMask} onClearMask={onClearMask}
            sam3Points={sam3Points} onClearSam3Points={onClearSam3Points}
          />
        )}
      </div>
    </div>
  )
}
