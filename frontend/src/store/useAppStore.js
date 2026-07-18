import { create } from 'zustand'
import React from 'react'
import { SmoothCameraFilter, AntiJitterFilter } from '../utils/math/smoothCamera'
import { normalizeSourceKeyframes } from '../utils/state/outputBlocks'

const useAppStore = create((set, get) => ({
  // ── Refs ──
  videoRef: React.createRef(),
  canvasRef: React.createRef(),
  
  // ── Video State ──
  videoRenderRect: null, setVideoRenderRect: (v) => set({ videoRenderRect: v }),
  videoPath: '', setVideoPath: (v) => set({ videoPath: v }),
  videoFPS: 30, setVideoFPS: (v) => set({ videoFPS: v }),
  currentTime: 0, setCurrentTime: (v) => set({ currentTime: v }),
  duration: 0, setDuration: (v) => set({ duration: v }),
  isPlaying: false, setIsPlaying: (v) => set({ isPlaying: v }),

  // ── Crop State ──
  dynCropBoxRef: { current: null },
  dynCropBox: null, 
  setDynCropBox: (v) => set(state => {
    const nextBox = typeof v === 'function' ? v(state.dynCropBox) : v
    state.dynCropBoxRef.current = nextBox
    return { dynCropBox: nextBox }
  }),
  dynCropEnabled: true, setDynCropEnabled: (v) => set({ dynCropEnabled: v }),
  
  // ── Keyframes ──
  dynKeyframesRef: { current: [] },
  dynKeyframes: [], 
  setDynKeyframes: (v) => set(state => {
    const rawNext = typeof v === 'function' ? v(state.dynKeyframes) : v
    const normalized = normalizeSourceKeyframes(rawNext, state.dynKeyframes)
    state.dynKeyframesRef.current = normalized
    return { dynKeyframes: normalized }
  }),
  outputBlocks: [], setOutputBlocks: (v) => set({ outputBlocks: v }),
  activeOutputBlockId: null, setActiveOutputBlockId: (v) => set({ activeOutputBlockId: v }),
  
  // ── Aspect ──
  dynAspect: 9 / 16, setDynAspect: (v) => set({ dynAspect: v }),
  
  // ── Scene ──
  sceneCuts: [], setSceneCuts: (v) => set({ sceneCuts: v }),
  sceneScanRange: null, setSceneScanRange: (v) => set({ sceneScanRange: v }),
  
  // ── Preview ──
  dynPreviewZoom: 1.0, setDynPreviewZoom: (v) => set({ dynPreviewZoom: v }),
  
  // ── Mode ──
  currentMode: 'dynamic', setCurrentMode: (v) => set({ currentMode: v }),
  
  // ── V5 Smooth ──
  v5SmoothEnabled: true, setV5SmoothEnabled: (v) => set({ v5SmoothEnabled: v }),
  v5EasingType: 'ease_out_cubic', setV5EasingType: (v) => set({ v5EasingType: v }),
  
  // ── Clip / Export ──
  startTime: '', setStartTime: (v) => set({ startTime: v }),
  endTime: '', setEndTime: (v) => set({ endTime: v }),
  dynClipCount: 0, setDynClipCount: (v) => set({ dynClipCount: v }),
  currentDynClipNumber: null, setCurrentDynClipNumber: (v) => set({ currentDynClipNumber: v }),
  exportMode: 'separate', setExportMode: (v) => set({ exportMode: v }),
  seekAmount: 5, setSeekAmount: (v) => set({ seekAmount: v }),
  nudgeStep: 1, setNudgeStep: (v) => set({ nudgeStep: v }),
  playbackRate: 1, setPlaybackRate: (v) => set({ playbackRate: v }),
  
  // ── Expanded KF Strip ──
  expandedKFVisible: false, setExpandedKFVisible: (v) => set({ expandedKFVisible: v }),
  expandedKFActiveIdx: -1, setExpandedKFActiveIdx: (v) => set({ expandedKFActiveIdx: v }),
  
  // ── AI Tracking ──
  aiTrackingJobId: null, setAiTrackingJobId: (v) => set({ aiTrackingJobId: v }),
  aiGhostBox: null, setAiGhostBox: (v) => set({ aiGhostBox: v }),
  aiPreviewActive: false, setAiPreviewActive: (v) => set({ aiPreviewActive: v }),
  
  // ── Filters ──
  smoothCameraFilter: new SmoothCameraFilter(),
  antiJitterFilter: new AntiJitterFilter(),
  
  // ── Toasts ──
  toasts: [], 
  showToast: (msg, type = 'info') => {
    const id = Date.now() + Math.random()
    set(state => ({ toasts: [...state.toasts, { id, msg, type }] }))
    setTimeout(() => {
      set(state => ({ toasts: state.toasts.filter(t => t.id !== id) }))
    }, 3000)
  },
  
  // ── Progress ──
  progress: { active: false, pct: 0, label: '' }, setProgress: (v) => set({ progress: v }),
  
  // ── Quality ──
  qualityPreset: 'medium', setQualityPreset: (v) => set({ qualityPreset: v }),
  resSelect: '1080p', setResSelect: (v) => set({ resSelect: v }),
  presetSelect: 'medium', setPresetSelect: (v) => set({ presetSelect: v }),
  customCrf: 23, setCustomCrf: (v) => set({ customCrf: v }),
  customRes: '', setCustomRes: (v) => set({ customRes: v }),
  encoderMode: 'auto', setEncoderMode: (v) => set({ encoderMode: v }),
  qualityOverrides: {}, setQualityOverrides: (v) => set({ qualityOverrides: v }),

  // ── UI Panels & Modals ──
  shortcutsOpen: false, setShortcutsOpen: (v) => set(s => ({ shortcutsOpen: typeof v === 'function' ? v(s.shortcutsOpen) : v })),
  gpuPanelOpen: false, setGpuPanelOpen: (v) => set(s => ({ gpuPanelOpen: typeof v === 'function' ? v(s.gpuPanelOpen) : v })),
  aiPanelOpen: false, setAiPanelOpen: (v) => set(s => ({ aiPanelOpen: typeof v === 'function' ? v(s.aiPanelOpen) : v })),
  gpuBadgeText: '💻 CPU', setGpuBadgeText: (v) => set({ gpuBadgeText: v }),

  // ── Scene Controls ──
  sceneSens: 'medium', setSceneSens: (v) => set({ sceneSens: v }),
  sceneKfDur: 10, setSceneKfDur: (v) => set({ sceneKfDur: v }),
  trackDur: 10, setTrackDur: (v) => set({ trackDur: v }),
  
  // ── AI Model & Tracking Config ──
  modelName: 'nano-seg', setModelName: (v) => set({ modelName: v }),
  classFilter: '0', setClassFilter: (v) => set({ classFilter: v }),
  detectInterval: 5, setDetectInterval: (v) => set({ detectInterval: v }),
  kfInterval: 1.0, setKfInterval: (v) => set({ kfInterval: v }),
  personConf: 0.35, setPersonConf: (v) => set({ personConf: v }),
  edgeCorrection: true, setEdgeCorrection: (v) => set({ edgeCorrection: v }),
  sceneThreshold: 50, setSceneThreshold: (v) => set({ sceneThreshold: v }),
  predictThreshold: 15, setPredictThreshold: (v) => set({ predictThreshold: v }),
  autopauseThreshold: 45, setAutopauseThreshold: (v) => set({ autopauseThreshold: v }),
  matchThresh: 0.75, setMatchThresh: (v) => set({ matchThresh: v }),
  trackBuffer: 90, setTrackBuffer: (v) => set({ trackBuffer: v }),
  minBoxArea: 100, setMinBoxArea: (v) => set({ minBoxArea: v }),
  trackerPreset: '', setTrackerPreset: (v) => set({ trackerPreset: v }),
  kfIntervalStrip: 0.5, setKfIntervalStrip: (v) => set({ kfIntervalStrip: v }),

  // ── Smooth / Jitter ──
  smoothPreset: 'default', setSmoothPreset: (v) => set({ smoothPreset: v }),
  smoothStrength: 0.85, setSmoothStrength: (v) => set({ smoothStrength: v }),
  smoothCamOn: true, setSmoothCamOn: (v) => set({ smoothCamOn: v }),
  jitterPreset: 'off', setJitterPreset: (v) => set({ jitterPreset: v }),
  jitterOn: false, setJitterOn: (v) => set({ jitterOn: v }),
  jitterDeadzone: 3, setJitterDeadzone: (v) => set({ jitterDeadzone: v }),

  // ── Preview (Order) ──
  orderedPreviewActive: false, setOrderedPreviewActive: (v) => set({ orderedPreviewActive: v })
}))

export default useAppStore
