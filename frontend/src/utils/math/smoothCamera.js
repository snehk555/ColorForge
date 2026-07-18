// ═══════════════════════════════════════════════════════════
// SMOOTH_CAMERA.JS — Global Smooth Camera & Anti-Jitter
// Ported from DynamicMode dyn_smooth_camera.js
// ═══════════════════════════════════════════════════════════

export const SMOOTH_PRESETS = {
  off: { enabled: false, strength: 0 },
  interview: { enabled: true, strength: 0.93 },
  default: { enabled: true, strength: 0.85 },
  cinematic: { enabled: true, strength: 0.90 },
  fast: { enabled: true, strength: 0.60 },
  vlog: { enabled: true, strength: 0.75 },
}

export const JITTER_PRESETS = {
  off: { enabled: false, deadZone: 0 },
  light: { enabled: true, deadZone: 2 },
  medium: { enabled: true, deadZone: 4 },
  strong: { enabled: true, deadZone: 7 },
  max: { enabled: true, deadZone: 10 },
}

export const TRACKER_PRESETS = {
  off: { label: '⬛ OFF', detect_interval: 5, kf_interval: 1.0, person_conf: 0.35, edge_correction: true, scene_threshold: 50, predict_threshold: 15, autopause_threshold: 45, match_thresh: 0.75, track_buffer: 90, min_box_area: 100 },
  beginner: { label: '🟢 Beginner', detect_interval: 3, kf_interval: 1.0, person_conf: 0.35, edge_correction: true, scene_threshold: 50, predict_threshold: 20, autopause_threshold: 60, match_thresh: 0.70, track_buffer: 120, min_box_area: 100 },
  balanced: { label: '🟡 Balanced', detect_interval: 5, kf_interval: 1.0, person_conf: 0.35, edge_correction: true, scene_threshold: 50, predict_threshold: 15, autopause_threshold: 45, match_thresh: 0.75, track_buffer: 90, min_box_area: 100 },
  professional: { label: '🔴 Pro', detect_interval: 2, kf_interval: 0.5, person_conf: 0.30, edge_correction: true, scene_threshold: 40, predict_threshold: 10, autopause_threshold: 30, match_thresh: 0.80, track_buffer: 60, min_box_area: 80 },
  interview: { label: '🎙️ Interview', detect_interval: 8, kf_interval: 2.0, person_conf: 0.40, edge_correction: true, scene_threshold: 75, predict_threshold: 25, autopause_threshold: 90, match_thresh: 0.70, track_buffer: 150, min_box_area: 100 },
  sports: { label: '⚡ Sports', detect_interval: 2, kf_interval: 0.25, person_conf: 0.25, edge_correction: false, scene_threshold: 30, predict_threshold: 8, autopause_threshold: 25, match_thresh: 0.65, track_buffer: 60, min_box_area: 50 },
}

export class SmoothCameraFilter {
  constructor() { this.enabled = true; this.strength = 0.85; this._smoothX = null; this._smoothY = null }
  reset() { this._smoothX = null; this._smoothY = null }
  apply(box) {
    if (!this.enabled || this.strength <= 0) return box
    if (this._smoothX === null) { this._smoothX = box.x; this._smoothY = box.y; return box }
    const s = this.strength
    this._smoothX = s * this._smoothX + (1 - s) * box.x
    this._smoothY = s * this._smoothY + (1 - s) * box.y
    return { x: Math.round(this._smoothX), y: Math.round(this._smoothY), w: box.w, h: box.h }
  }
}

export class AntiJitterFilter {
  constructor() { this.enabled = false; this.deadZone = 3; this._lastBox = null }
  reset() { this._lastBox = null }
  apply(box) {
    if (!this.enabled || this.deadZone <= 0) return box
    if (this._lastBox === null) { this._lastBox = { ...box }; return box }
    const dx = Math.abs(box.x - this._lastBox.x)
    const dy = Math.abs(box.y - this._lastBox.y)
    if (dx < this.deadZone && dy < this.deadZone) return this._lastBox
    this._lastBox = { ...box }
    return box
  }
}

export function applyCameraFilters(box, smoothCamera, antiJitter) {
  let result = { ...box }
  result = antiJitter.apply(result)
  result = smoothCamera.apply(result)
  return result
}
