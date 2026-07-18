// ═══════════════════════════════════════════════════════════
// V5Panel.jsx — AI Tracker Settings Panel
// Ported from DynamicMode dyn_v5_panel.js + dyn_smooth_camera.js
// ═══════════════════════════════════════════════════════════
import React, { useState, useCallback } from 'react'
import { SMOOTH_PRESETS, JITTER_PRESETS, TRACKER_PRESETS } from '../utils/smoothCamera'

export default function V5Panel({ state, aiActions, cloudTracking }) {
  const { smoothCameraRef, antiJitterRef, showToast, v5EasingType, setV5EasingType, v5SmoothEnabled, setV5SmoothEnabled } = state
  const { startTracking, cancelTracking } = aiActions

  const [panelVisible, setPanelVisible] = useState(false)
  const [cutModeActive, setCutModeActive] = useState(false)
  const [modelName, setModelName] = useState('nano-seg')
  const [trackDuration, setTrackDuration] = useState(0)
  const [trackerPreset, setTrackerPreset] = useState('balanced')

  // Smooth camera UI state
  const [smoothPreset, setSmoothPreset] = useState('default')
  const [smoothEnabled, setSmoothEnabled] = useState(true)
  const [smoothStrength, setSmoothStrength] = useState(0.85)
  const [jitterPreset, setJitterPreset] = useState('off')
  const [jitterEnabled, setJitterEnabled] = useState(false)
  const [jitterDeadzone, setJitterDeadzone] = useState(3)

  // Tracker config UI state
  const [detectInterval, setDetectInterval] = useState(5)
  const [kfInterval, setKfInterval] = useState(1.0)
  const [personConf, setPersonConf] = useState(0.35)
  const [edgeCorrection, setEdgeCorrection] = useState(true)
  const [classFilter, setClassFilter] = useState('0')

  const applyTrackerPreset = useCallback((name) => {
    const p = TRACKER_PRESETS[name]
    if (!p) return
    setTrackerPreset(name)
    setDetectInterval(p.detect_interval)
    setKfInterval(p.kf_interval)
    setPersonConf(p.person_conf)
    setEdgeCorrection(p.edge_correction)

    // Apply matching smooth/jitter
    const smoothMap = { off: 'off', interview: 'interview', sports: 'fast', professional: 'cinematic' }
    const jitterMap = { off: 'off', interview: 'strong', sports: 'off', professional: 'light' }
    applySmoothPreset(smoothMap[name] || 'default')
    applyJitterPreset(jitterMap[name] || 'medium')
    showToast(`🎯 Preset: ${p.label}`, 'info')
    if (name !== 'off') setPanelVisible(true)
  }, [showToast])

  const applySmoothPreset = useCallback((name) => {
    const p = SMOOTH_PRESETS[name]
    if (!p) return
    setSmoothPreset(name); setSmoothEnabled(p.enabled); setSmoothStrength(p.strength)
    smoothCameraRef.current.enabled = p.enabled
    smoothCameraRef.current.strength = p.strength
    smoothCameraRef.current.reset()
  }, [smoothCameraRef])

  const applyJitterPreset = useCallback((name) => {
    const p = JITTER_PRESETS[name]
    if (!p) return
    setJitterPreset(name); setJitterEnabled(p.enabled); setJitterDeadzone(p.deadZone)
    antiJitterRef.current.enabled = p.enabled
    antiJitterRef.current.deadZone = p.deadZone
    antiJitterRef.current.reset()
  }, [antiJitterRef])

  const handleTrack = useCallback(() => {
    const config = {
      detect_interval: detectInterval, keyframe_interval_sec: kfInterval,
      person_confidence: personConf, edge_correction: edgeCorrection,
      class_ids: classFilter === 'all' ? [] : [parseInt(classFilter)],
      anti_jitter: jitterEnabled ? jitterDeadzone : 0, aspect_lock: true,
      use_remote: cloudTracking?.useRemoteGpu || false,
      remote_url: cloudTracking?.remoteGpuUrl || ''
    }
    startTracking(modelName, trackDuration, config)
  }, [startTracking, modelName, trackDuration, detectInterval, kfInterval, personConf, edgeCorrection, classFilter, jitterEnabled, jitterDeadzone, cloudTracking])

  return (
    <div className="v5-panel-section">
      {/* Track Button Row */}
      <div className="control-row">
        <select className="select-sm" value={modelName} onChange={e => setModelName(e.target.value)} title="AI Model">
          <option value="nano-seg">Nano-Seg</option>
          <option value="small-seg">Small-Seg</option>
          <option value="medium-seg">Medium-Seg</option>
          <option value="large-seg">Large-Seg</option>
        </select>
        <select className="select-sm" value={trackDuration} onChange={e => setTrackDuration(parseFloat(e.target.value))} title="Track Duration">
          <option value="0">J/K Range</option>
          <option value="10">10s</option>
          <option value="30">30s</option>
          <option value="60">60s</option>
          <option value="120">2min</option>
          <option value="300">5min</option>
        </select>
        <button className="btn-accent" onClick={handleTrack} id="ai-track-btn">
          <i className="ri-focus-3-line"></i> Track
        </button>
        <button className="btn-sm btn-danger" onClick={cancelTracking} title="Cancel Tracking">
          <i className="ri-stop-circle-line"></i>
        </button>
      </div>

      {/* Preset Row */}
      <div className="control-row">
        <select className="select-sm" value={trackerPreset} onChange={e => applyTrackerPreset(e.target.value)} title="Tracker Preset">
          {Object.entries(TRACKER_PRESETS).map(([k, v]) => (
            <option key={k} value={k}>{v.label}</option>
          ))}
        </select>
        <button className="btn-sm" onClick={() => setPanelVisible(v => !v)} title="Advanced Settings">
          <i className="ri-settings-3-line"></i>
        </button>
      </div>

      {/* Advanced Settings Panel */}
      {panelVisible && (
        <div className="ai-tracker-panel" id="ai-tracker-panel">
          <div className="panel-section">
            <label>Detect Interval: <input type="number" className="input-sm" value={detectInterval} onChange={e => setDetectInterval(parseInt(e.target.value))} min="1" max="30" /></label>
            <label>KF Interval: <input type="number" className="input-sm" value={kfInterval} onChange={e => setKfInterval(parseFloat(e.target.value))} step="0.25" min="0.25" max="5" /></label>
            <label>Person Conf: <input type="number" className="input-sm" value={personConf} onChange={e => setPersonConf(parseFloat(e.target.value))} step="0.05" min="0.1" max="0.9" /></label>
            <label><input type="checkbox" checked={edgeCorrection} onChange={e => setEdgeCorrection(e.target.checked)} /> Edge Correction</label>
            <label>Class: <select className="select-sm" value={classFilter} onChange={e => setClassFilter(e.target.value)}>
              <option value="0">Person</option>
              <option value="all">All</option>
            </select></label>
          </div>

          {/* Smooth Camera */}
          <div className="panel-section">
            <label>Smooth Camera:
              <select className="select-sm" value={smoothPreset} onChange={e => applySmoothPreset(e.target.value)}>
                {Object.keys(SMOOTH_PRESETS).map(k => <option key={k} value={k}>{k}</option>)}
                <option value="manual">Manual</option>
              </select>
            </label>
            <label><input type="checkbox" checked={smoothEnabled} onChange={e => { setSmoothEnabled(e.target.checked); smoothCameraRef.current.enabled = e.target.checked; smoothCameraRef.current.reset() }} /> Enabled</label>
            <label>Strength: <input type="range" min="0" max="0.99" step="0.01" value={smoothStrength} onChange={e => { setSmoothStrength(parseFloat(e.target.value)); smoothCameraRef.current.strength = parseFloat(e.target.value) }} disabled={!smoothEnabled} /> {smoothStrength.toFixed(2)}</label>
          </div>

          {/* Anti-Jitter */}
          <div className="panel-section">
            <label>Anti-Jitter:
              <select className="select-sm" value={jitterPreset} onChange={e => applyJitterPreset(e.target.value)}>
                {Object.keys(JITTER_PRESETS).map(k => <option key={k} value={k}>{k}</option>)}
                <option value="manual">Manual</option>
              </select>
            </label>
            <label><input type="checkbox" checked={jitterEnabled} onChange={e => { setJitterEnabled(e.target.checked); antiJitterRef.current.enabled = e.target.checked; antiJitterRef.current.reset() }} /> Enabled</label>
            <label>Deadzone: <input type="range" min="0" max="15" step="1" value={jitterDeadzone} onChange={e => { setJitterDeadzone(parseInt(e.target.value)); antiJitterRef.current.deadZone = parseInt(e.target.value) }} disabled={!jitterEnabled} /> {jitterDeadzone}px</label>
          </div>

          {/* Easing */}
          <div className="panel-section">
            <label>Easing: <select className="select-sm" value={v5EasingType} onChange={e => setV5EasingType(e.target.value)}>
              <option value="linear">Linear</option>
              <option value="ease_out_cubic">Ease Out Cubic</option>
              <option value="ease_in_out_cubic">Ease In Out Cubic</option>
              <option value="ease_out_quart">Ease Out Quart</option>
              <option value="ease_in_out_quart">Ease In Out Quart</option>
              <option value="ease_out_expo">Ease Out Expo</option>
              <option value="ease_out_bounce">Ease Out Bounce</option>
              <option value="ease_out_elastic">Ease Out Elastic</option>
              <option value="ease_out_back">Ease Out Back</option>
            </select></label>
            <label><input type="checkbox" checked={v5SmoothEnabled} onChange={e => setV5SmoothEnabled(e.target.checked)} /> V5 Smooth Motion</label>
          </div>
        </div>
      )}
    </div>
  )
}
