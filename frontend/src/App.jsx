import { useState, useCallback, useRef, useEffect } from 'react'
import useAppStore from './store/useAppStore'
import useKeyframes from './hooks/core/useKeyframes'
import useMouseEvents from './hooks/core/useMouseEvents'
import useKeyboard from './hooks/core/useKeyboard'
import useAiTracking from './hooks/ai/useAiTracking'
import useSceneDetect from './hooks/ai/useSceneDetect'
import useSaveExport from './hooks/export/useSaveExport'
import useCloudTracking from './hooks/ai/useCloudTracking'
import useCloudExport from './hooks/export/useCloudExport'
import useHeartbeat from './hooks/core/useHeartbeat'
import useColorGrading from './hooks/grading/useColorGrading'
import useSam3Interactive from './hooks/ai/useSam3Interactive'
import useWebGLGrading from './hooks/grading/useWebGLGrading'
import { createDefaultBox, clampBox } from './utils/video/cropBox'
import { recalcBoxForAspect } from './utils/video/aspectZoom'
import { drawDynOverlay, drawGhostBox } from './utils/canvas/drawOverlay'
import { applyCameraFilters, SMOOTH_PRESETS, JITTER_PRESETS, TRACKER_PRESETS } from './utils/math/smoothCamera'
import { fetchVideoFPS } from './utils/video/videoFps'
import { formatTimePrecise } from './utils/state/dynUtils'
import { API_BASE } from './utils/core/apiConfig'
import ToastContainer from './components/feedback/ToastContainer'
import ProgressBar from './components/feedback/ProgressBar'
import KeyframeStrip from './components/timeline/KeyframeStrip'
import TimelineBar from './components/timeline/TimelineBar'
import TopBar from './components/layout/TopBar'
import VideoRow from './components/layout/VideoRow'
import InfoBar from './components/layout/InfoBar'
import SharedControls from './components/controls/SharedControls'
import DynamicControls from './components/controls/DynamicControls'
import DynamicClips from './components/controls/DynamicClips'
import ColorGradingPanel from './components/grading/ColorGradingPanel'
import ShortcutsModal from './components/modals/ShortcutsModal'
import AITrackerPanel from './components/panels/AITrackerPanel'
import QualityPanel from './components/panels/QualityPanel'

import {
  buildOutputBlocks,
} from './utils/state/outputBlocks'
import './styles/main.css'

const API = API_BASE
function App() {
  const S = useAppStore()
  const kf = useKeyframes()
  useMouseEvents()
  useKeyboard(kf)
  const gpuBadgeUpdateCb = useCallback((override) => {
    if (override) { setGpuBadgeText(override); return }
    // Re-fetch device status when override is null (reset)
    fetch(`${API}/api/tracker-status`).then(r => r.json()).then(d => {
      if (d.success) {
        const dev = d.device || 'cpu'
        setGpuBadgeText(dev === 'cuda' ? '⚡ GPU' : '💻 CPU')
      } else { setGpuBadgeText('💻 CPU') }
    }).catch(() => setGpuBadgeText('💻 CPU'))
  }, [])
  const ai = useAiTracking({ onGpuBadgeUpdate: gpuBadgeUpdateCb })
  const sc = useSceneDetect()
  const ct = useCloudTracking()
  const ce = useCloudExport()
  const cg = useColorGrading({
    remoteUrl: (S.encoderMode === 'cloud' || ct.useRemoteGpu) ? ct.remoteGpuUrl : null,
    cloudMode: S.encoderMode === 'cloud' ? 'drive' : ct.cloudMode,
    driveVideoPath: S.encoderMode === 'cloud' ? ce.gpuExportVideoPath : ct.driveVideoPath,
  })
  const ex = useSaveExport(cg)
  useHeartbeat()
  const sam3 = useSam3Interactive()

  const previewRef = useRef(null)
  const webglCanvasRef = useRef(null)

  // ═── WebGL real-time grading engine ──═
  useWebGLGrading(
    webglCanvasRef, S.videoRef,
    cg.fgParams, cg.bgParams, cg.globalParams,
    cg.maskDataUrl, cg.gradingPanelOpen, cg.curvesData
  )
  // Using Zustand state instead of local useState
  const { 
    shortcutsOpen, setShortcutsOpen, gpuPanelOpen, setGpuPanelOpen, aiPanelOpen, setAiPanelOpen,
    sceneSens, setSceneSens, sceneKfDur, setSceneKfDur, trackDur, setTrackDur,
    modelName, setModelName, classFilter, setClassFilter,
    smoothPreset, setSmoothPreset, smoothStrength, setSmoothStrength, smoothCamOn, setSmoothCamOn,
    jitterPreset, setJitterPreset, jitterOn, setJitterOn, jitterDeadzone, setJitterDeadzone,
    detectInterval, setDetectInterval, kfInterval, setKfInterval, personConf, setPersonConf,
    edgeCorrection, setEdgeCorrection, sceneThreshold, setSceneThreshold,
    predictThreshold, setPredictThreshold, autopauseThreshold, setAutopauseThreshold,
    matchThresh, setMatchThresh, trackBuffer, setTrackBuffer, minBoxArea, setMinBoxArea,
    trackerPreset, setTrackerPreset, kfIntervalStrip, setKfIntervalStrip,
    gpuBadgeText, setGpuBadgeText, orderedPreviewActive, setOrderedPreviewActive
  } = S

  // ── GPU Badge: auto-detect device on mount (matching original dyn_state.js:updateGPUBadge) ──
  useEffect(() => {
    fetch(`${API}/api/tracker-status`).then(r => r.json()).then(d => {
      if (d.success) {
        const dev = d.device || 'cpu'
        setGpuBadgeText(dev === 'cuda' ? '⚡ GPU' : '💻 CPU')
      }
    }).catch(() => { })
  }, [])

  const visibleOutputBlocks = S.outputBlocks.filter((block) => !block.deleted)
  const keptOutputBlocks = visibleOutputBlocks.filter((block) => !block.removed)
  const orderedPreviewIndexRef = useRef(0)
  const orderedPreviewMutedRef = useRef(false)


  const serializeGradingState = useCallback(() => ({
    enabled: !!cg.gradingPanelOpen,
    mask_mode: cg.maskMode,
    yolo_model: cg.yoloModel,
    class_filter: cg.classFilter,
    sam3_text_prompt: cg.sam3TextPrompt,
    mask: cg.currentMask || null,
    fg_params: cg.fgParams,
    bg_params: cg.bgParams,
    global_params: cg.globalParams,
    curves: cg.curvesData || null,
  }), [
    cg.bgParams,
    cg.classFilter,
    cg.curvesData,
    cg.currentMask,
    cg.fgParams,
    cg.globalParams,
    cg.gradingPanelOpen,
    cg.maskMode,
    cg.sam3TextPrompt,
    cg.yoloModel,
  ])

  // Video
  const loadVideo = useCallback(() => {
    if (!S.videoPath.trim()) { S.showToast('Select a video first!', 'error'); return }
    const v = S.videoRef.current; if (!v) return
    v.src = `${API}/api/stream-video?path=${encodeURIComponent(S.videoPath)}`; v.load()
  }, [S.videoPath, S.videoRef, S.showToast])

  const pickFile = useCallback(async () => {
    try {
      S.showToast('Opening file picker...', 'info')
      const r = await fetch(`${API}/api/pick-file`)
      const d = await r.json()
      console.log('[PICK-FILE] Response:', d)
      if (d.path && d.path.length > 0) {
        S.setVideoPath(d.path)
        S.showToast(`File selected: ${d.path.split(/[\\/]/).pop()}`, 'success')
        // Don't auto-load — user clicks Load button separately (matching original)
      } else {
        S.showToast('No file selected', 'info')
      }
    } catch (e) {
      console.error('[PICK-FILE] Error:', e)
      S.showToast('File picker error: ' + e.message, 'error')
    }
  }, [S.setVideoPath, S.showToast])

  const onReady = useCallback(() => {
    const v = S.videoRef.current; if (!v) return
    S.setDuration(v.duration)
    fetchVideoFPS(S.videoPath).then(fps => S.setVideoFPS(fps))
    updateLayout()
    S.showToast('Video loaded!', 'success')
  }, [S])

  // ── CRITICAL: Video/Canvas Resize Logic (from dyn_state.js setupVideoResize) ──
  const updateLayout = useCallback(() => {
    const video = S.videoRef.current
    const canvas = S.canvasRef.current
    const wrapper = document.getElementById('video-wrapper')
    if (!video || !wrapper || !canvas || !video.videoWidth) return

    // Size wrapper to video aspect ratio
    const videoAspect = video.videoWidth / video.videoHeight
    const maxH = Math.min(window.innerHeight * 0.6, 560)
    let wH = maxH, wW = maxH * videoAspect
    const avail = wrapper.parentElement?.clientWidth || 800
    if (wW > avail) { wW = avail; wH = avail / videoAspect }
    wrapper.style.width = Math.round(wW) + 'px'
    wrapper.style.height = Math.round(wH) + 'px'

    // Canvas pixel-perfect sync (from original dyn_state.js)
    const eW = video.clientWidth, eH = video.clientHeight
    const vA = video.videoWidth / video.videoHeight
    const eA = eW / eH
    let rW, rH, rX, rY
    if (eA > vA) { rH = eH; rW = eH * vA; rX = (eW - rW) / 2; rY = 0 }
    else { rW = eW; rH = eW / vA; rX = 0; rY = (eH - rH) / 2 }

    canvas.width = Math.round(rW)
    canvas.height = Math.round(rH)
    canvas.style.width = Math.round(rW) + 'px'
    canvas.style.height = Math.round(rH) + 'px'
    canvas.style.left = Math.round(rX) + 'px'
    canvas.style.top = Math.round(rY) + 'px'

    // Set videoRenderRect for crop box coordinate mapping
    S.setVideoRenderRect({ x: rX, y: rY, w: rW, h: rH })

    // Create default crop box on first load
    if (!S.dynCropBox) S.setDynCropBox(createDefaultBox(Math.round(rW), Math.round(rH), S.dynAspect))

    // Size preview frame
    const previewFrame = document.getElementById('preview-frame')
    const pc = previewRef.current
    if (previewFrame && pc) {
      const pw = previewFrame.clientWidth - 8
      const ph = previewFrame.clientHeight - 8
      const pAspect = S.dynAspect || 0.5625
      let cw, ch
      if (pw / ph > pAspect) { ch = ph; cw = ph * pAspect } else { cw = pw; ch = pw / pAspect }
      pc.width = Math.round(cw)
      pc.height = Math.round(ch)
    }

    // ── CRITICAL: Original Timeline Width Sync (from dyn_state.js) ──
    const timelineBar = document.querySelector('.timeline-bar')
    if (wrapper && timelineBar) {
      const w = wrapper.getBoundingClientRect().width
      if (w > 50) timelineBar.style.maxWidth = Math.round(w) + 'px'
    }
  }, [S.videoRef, S.canvasRef, S.dynAspect, S.dynCropBox, S.setVideoRenderRect, S.setDynCropBox])

  // Window resize listener
  useEffect(() => {
    window.addEventListener('resize', updateLayout)
    return () => window.removeEventListener('resize', updateLayout)
  }, [updateLayout])

  const togglePlay = useCallback(() => {
    const v = S.videoRef.current; if (!v) return
    if (v.paused) { v.play(); S.setIsPlaying(true) } else { v.pause(); S.setIsPlaying(false) }
  }, [S.videoRef, S.setIsPlaying])

  const seekTo = useCallback(val => {
    const v = S.videoRef.current; if (!v || !v.duration) return; v.currentTime = (val / 100) * v.duration
  }, [S.videoRef])

  const setSpeed = useCallback(val => {
    const v = S.videoRef.current; if (v) v.playbackRate = parseFloat(val); S.setPlaybackRate(parseFloat(val))
  }, [S.videoRef, S.setPlaybackRate])

  const jumpToStart = useCallback(() => { const v = S.videoRef.current; if (v && S.startTime) v.currentTime = parseFloat(S.startTime) }, [S.videoRef, S.startTime])
  const jumpToEnd = useCallback(() => { const v = S.videoRef.current; if (v && S.endTime) v.currentTime = parseFloat(S.endTime) }, [S.videoRef, S.endTime])

  const setAspect = useCallback((a) => {
    const map = { '9:16': 9 / 16, '4:5': 4 / 5, '1:1': 1 }
    const newAspect = map[a] || 9 / 16
    S.setDynAspect(newAspect)
    // Physically resize crop box (original dyn_aspect_zoom.js lines 10-22)
    const canvas = S.canvasRef.current
    if (canvas && S.dynCropBox) {
      S.setDynCropBox(recalcBoxForAspect(S.dynCropBox, newAspect, canvas.width, canvas.height))
    }
    S.showToast(`Dynamic aspect: ${a}`, 'info')
  }, [S.setDynAspect, S.canvasRef, S.dynCropBox, S.setDynCropBox, S.showToast])

  // Smooth preset apply
  const applySmoothPreset = useCallback((val) => {
    setSmoothPreset(val)
    const p = SMOOTH_PRESETS[val]
    if (p) { S.smoothCameraRef.current.enabled = p.enabled; S.smoothCameraRef.current.strength = p.strength; setSmoothCamOn(p.enabled); setSmoothStrength(p.strength) }
  }, [S.smoothCameraRef])

  const applyJitterPreset = useCallback((val) => {
    setJitterPreset(val)
    const p = JITTER_PRESETS[val]
    if (p) { S.antiJitterRef.current.enabled = p.enabled; S.antiJitterRef.current.deadZone = p.deadZone; setJitterOn(p.enabled); setJitterDeadzone(p.deadZone) }
  }, [S.antiJitterRef])

  const applyTrackerPresetFn = useCallback((val) => {
    setTrackerPreset(val)
    const p = TRACKER_PRESETS[val]; if (!p) return
    setDetectInterval(p.detect_interval); setKfInterval(p.kf_interval); setPersonConf(p.person_conf)
    setEdgeCorrection(p.edge_correction); setSceneThreshold(p.scene_threshold)
    setPredictThreshold(p.predict_threshold); setAutopauseThreshold(p.autopause_threshold)
    setMatchThresh(p.match_thresh); setTrackBuffer(p.track_buffer); setMinBoxArea(p.min_box_area)
    S.showToast(`Preset applied: ${p.label}`, 'info')
  }, [S.showToast])

  const applyAITimeRange = useCallback(() => {
    if (S.dynKeyframes.length === 0) {
      S.showToast('No AI keyframes yet — Track first!', 'error')
      return
    }
    const firstT = S.dynKeyframes[0].time
    const lastT = S.dynKeyframes[S.dynKeyframes.length - 1].time
    S.setStartTime(firstT.toFixed(2)); S.setEndTime(lastT.toFixed(2))
    S.showToast(`Applied: ${firstT.toFixed(1)}s → ${lastT.toFixed(1)}s`, 'success')
  }, [S.dynKeyframes, S.setStartTime, S.setEndTime, S.showToast])

  const getAiConfig = useCallback(() => ({
    detect_interval: detectInterval, kf_interval: kfInterval, person_conf: personConf,
    edge_correction: edgeCorrection, scene_threshold: sceneThreshold,
    predict_threshold: predictThreshold, autopause_threshold: autopauseThreshold,
    match_thresh: matchThresh, track_buffer: trackBuffer, min_box_area: minBoxArea,
    class_ids: classFilter === 'all' ? [] : [parseInt(classFilter)],
    anti_jitter: jitterOn ? jitterDeadzone : 0,
    aspect_lock: true
  }), [detectInterval, kfInterval, personConf, edgeCorrection, sceneThreshold, predictThreshold, autopauseThreshold, matchThresh, trackBuffer, minBoxArea, classFilter, jitterOn, jitterDeadzone])

  // ── Smart AI Track (routes through Cloud when enabled) ──
  const smartStartTracking = useCallback(async () => {
    const video = S.videoRef.current
    const canvas = S.canvasRef.current
    if (!S.videoPath) { S.showToast('⚠️ Please load a video first!', 'error'); return }
    if (!S.dynCropBox) { S.showToast('⚠️ Please create a crop box first!', 'error'); return }

    const config = getAiConfig()
    const cloudMode = ct.getCloudMode()

    // Cloud routing — Drive mode only
    if (cloudMode === 'drive') {
      let st = parseFloat(S.startTime) || video.currentTime
      let et = parseFloat(S.endTime) || st + (trackDur > 0 ? trackDur : 60)
      const initBox = { x: Math.round(S.dynCropBox.x), y: Math.round(S.dynCropBox.y), w: Math.round(S.dynCropBox.w), h: Math.round(S.dynCropBox.h) }
      const playerSize = { w: canvas.width, h: canvas.height }
      setGpuBadgeText(`☁️ Cloud Drive...`)
      const started = await ct.startCloudTracking(S.videoPath, st, et, initBox, playerSize, modelName, config)
      if (!started) {
        setGpuBadgeText('🖥️ CPU') // Reset badge since it failed
      }
      return // Abort! Don't silently fall back to local CPU
    }

    setGpuBadgeText('🖥️ Local Tracking...')
    ai.startTracking(modelName, trackDur, config)
  }, [S, ai, ct, modelName, trackDur, getAiConfig])

  // ── Smart Cancel (cancels both cloud and local) ──
  const smartCancelTracking = useCallback(() => {
    if (ct.cloudJobId) {
      ct.cancelCloudJob()
      S.showToast('🛑 Cloud tracking cancelled', 'info')
      setGpuBadgeText('\ud83d\udcbb CPU')
      return
    }
    ai.cancelTracking()
    gpuBadgeUpdateCb(null)
  }, [ct, ai, S, gpuBadgeUpdateCb])

  useEffect(() => {
    const nextBlocks = buildOutputBlocks(S.dynKeyframes, S.outputBlocks, {
      clipStart: S.startTime === '' ? null : Number(S.startTime),
      clipEnd: S.endTime === '' ? null : Number(S.endTime),
    })
    S.setOutputBlocks(nextBlocks)
  }, [S.dynKeyframes, S.endTime, S.startTime])


  // ── Original Export Router (matches dyn_state.js:handleExport) ──
  const handleExport = useCallback(async () => {
    const hasDynamicBlocks = S.outputBlocks.some((block) => !block.deleted && !block.removed)
    const hasDynamicWork = S.dynKeyframes.length > 0 || hasDynamicBlocks

    if (cg.gradingPanelOpen && !hasDynamicWork) {
      cg.exportGradedVideo()
      return
    }

    if (S.encoderMode === 'cloud') {
      const res = await ce.startSmartExport(ct.remoteGpuUrl, {
        grading: serializeGradingState(),
      })
      if (res && res.type === 'local_fallback') {
        ex.processExport()
      }
    } else {
      ex.processExport()
    }
  }, [S, ce, cg, ct.remoteGpuUrl, ex, serializeGradingState])

  useEffect(() => {
    const video = S.videoRef.current
    if (video) {
      video.pause()
      video.muted = orderedPreviewMutedRef.current
    }
    setOrderedPreviewActive(false)
    orderedPreviewIndexRef.current = 0
    S.setOutputBlocks([])
    S.setActiveOutputBlockId(null)
  }, [S.videoPath])


  const stopOrderedPreview = useCallback((toastMessage = null, toastType = 'info') => {
    const video = S.videoRef.current
    if (video) {
      video.pause()
      video.muted = orderedPreviewMutedRef.current
    }
    orderedPreviewIndexRef.current = 0
    setOrderedPreviewActive(false)
    if (toastMessage) {
      S.showToast(toastMessage, toastType)
    }
  }, [S])

  const toggleOrderedPreview = useCallback(() => {
    const video = S.videoRef.current
    if (!video) return

    if (orderedPreviewActive) {
      stopOrderedPreview('Order preview stopped')
      return
    }

    if (!keptOutputBlocks.length) {
      S.showToast('No visible blocks to preview', 'error')
      return
    }

    if (S.aiPreviewActive) {
      S.setAiPreviewActive(false)
    }

    orderedPreviewMutedRef.current = !!video.muted
    orderedPreviewIndexRef.current = 0
    setOrderedPreviewActive(true)
    video.pause()
    video.muted = keptOutputBlocks[0].audio_enabled === false
    video.currentTime = keptOutputBlocks[0].source_start
    const playPromise = video.play()
    if (playPromise?.catch) playPromise.catch(() => {})
    S.showToast(`▶ Order Preview — ${keptOutputBlocks.length} block${keptOutputBlocks.length === 1 ? '' : 's'}`, 'info')
  }, [S, keptOutputBlocks, orderedPreviewActive, stopOrderedPreview])

  // Preview loop
  useEffect(() => {
    let running = true, raf
    function tick() {
      if (!running) return
      const v = S.videoRef.current, c = S.canvasRef.current
      if (orderedPreviewActive && v) {
        const currentBlock = keptOutputBlocks[orderedPreviewIndexRef.current]
        if (!currentBlock) {
          stopOrderedPreview('Order preview finished', 'success')
          return
        }
        const previewEnd = Math.max(currentBlock.source_start + 0.001, currentBlock.source_end - 0.01)
        if (v.paused) {
          const playPromise = v.play()
          if (playPromise?.catch) playPromise.catch(() => {})
        }
        v.muted = currentBlock.audio_enabled === false
        if (v.currentTime >= previewEnd) {
          const nextIndex = orderedPreviewIndexRef.current + 1
          if (nextIndex >= keptOutputBlocks.length) {
            stopOrderedPreview('Order preview finished', 'success')
            return
          }
          const nextBlock = keptOutputBlocks[nextIndex]
          orderedPreviewIndexRef.current = nextIndex
          v.pause()
          v.muted = nextBlock.audio_enabled === false
          v.currentTime = nextBlock.source_start
          const playPromise = v.play()
          if (playPromise?.catch) playPromise.catch(() => {})
        }
      }
      if (v && c && !v.paused && S.dynKeyframes.length > 0) {
        // Auto-stop preview at last KF (matching original dyn_ai_preview.js)
        if (S.aiPreviewActive && !orderedPreviewActive) {
          const lastKf = S.dynKeyframes[S.dynKeyframes.length - 1]
          if (v.currentTime > lastKf.time + 0.5) {
            S.setAiPreviewActive(false)
            v.pause()
            return
          }
        }
        const box = kf.applyKeyframeAtTime(v.currentTime)
        if (box) { const f = applyCameraFilters(box, S.smoothCameraRef.current, S.antiJitterRef.current); S.setDynCropBox(f) }
      }
      if (c && c.getContext) {
        const ctx = c.getContext('2d')
        drawDynOverlay(ctx, c, S.dynCropBox, S.dynCropEnabled, S.dynKeyframes, S.videoRef.current, S.videoRenderRect)
        if (S.aiGhostBox) drawGhostBox(ctx, S.aiGhostBox)
        // Draw PREVIEW label during preview mode
        if (orderedPreviewActive && S.dynCropBox && v && keptOutputBlocks.length > 0) {
          const currentBlock = keptOutputBlocks[Math.min(orderedPreviewIndexRef.current, keptOutputBlocks.length - 1)]
          ctx.save()
          ctx.font = 'bold 12px Inter, monospace'
          ctx.fillStyle = 'rgba(0,229,255,0.95)'
          ctx.fillText(
            `▶ ORDER ${orderedPreviewIndexRef.current + 1}/${keptOutputBlocks.length} ${currentBlock.display_label} SRC ${formatTimePrecise(currentBlock.source_start)} -> ${formatTimePrecise(currentBlock.source_end)} | OUT ${formatTimePrecise(currentBlock.export_timeline_start)} -> ${formatTimePrecise(currentBlock.export_timeline_end)}`,
            S.dynCropBox.x + 4,
            S.dynCropBox.y + 14
          )
          ctx.restore()
        } else if (S.aiPreviewActive && S.dynCropBox && v) {
          ctx.save()
          ctx.font = 'bold 12px Inter, monospace'
          ctx.fillStyle = 'rgba(255,215,0,0.9)'
          ctx.fillText(`▶ PREVIEW ${v.currentTime.toFixed(1)}s`, S.dynCropBox.x + 4, S.dynCropBox.y + 14)
          ctx.restore()
        }
      }
      // Preview canvas — draw from WebGL canvas (graded) if active, else raw video
      const pc = previewRef.current, vid = S.videoRef.current
      if (pc && vid && S.dynCropBox && S.dynCropEnabled && vid.videoWidth && S.videoRenderRect) {
        const px = pc.getContext('2d'), PW = 230, PH = Math.round(PW / (S.dynAspect || 0.5625))
        pc.width = PW; pc.height = PH; px.fillStyle = '#000'; px.fillRect(0, 0, PW, PH)
        try {
          // Use WebGL canvas as source when grading is active, else raw video
          const drawSrc = (cg.gradingPanelOpen && webglCanvasRef.current && webglCanvasRef.current.width > 0)
            ? webglCanvasRef.current : vid
          const z = S.dynPreviewZoom, sX = vid.videoWidth / S.videoRenderRect.w, sY = vid.videoHeight / S.videoRenderRect.h
          const cW = S.dynCropBox.w * sX / z, cH = S.dynCropBox.h * sY / z
          const cCX = (S.dynCropBox.x + S.dynCropBox.w / 2) * sX, cCY = (S.dynCropBox.y + S.dynCropBox.h / 2) * sY
          px.drawImage(drawSrc, Math.max(0, cCX - cW / 2), Math.max(0, cCY - cH / 2), cW, cH, 0, 0, PW, PH)
        } catch (e) { }
      }
      raf = requestAnimationFrame(tick)
    }
    tick()
    return () => { running = false; cancelAnimationFrame(raf) }
  }, [S.dynKeyframes, S.dynCropBox, S.dynCropEnabled, S.videoRenderRect, S.aiGhostBox, S.aiPreviewActive, S.dynPreviewZoom, S.dynAspect, cg.gradingPanelOpen, keptOutputBlocks, orderedPreviewActive, stopOrderedPreview])

  // ── AI Preview Toggle (matching original dyn_ai_preview.js) ──
  const toggleAIPreview = useCallback(() => {
    const v = S.videoRef.current
    if (!v) return
    if (S.aiPreviewActive) {
      S.setAiPreviewActive(false)
      v.pause()
      S.showToast('Preview stopped', 'info')
      return
    }
    if (S.dynKeyframes.length < 2) {
      S.showToast('⚠️ Minimum 2 keyframes needed for preview', 'info')
      return
    }
    if (orderedPreviewActive) {
      stopOrderedPreview()
    }
    S.setAiPreviewActive(true)
    v.currentTime = S.dynKeyframes[0].time
    v.play()
    S.showToast('▶ AI Preview — watching crop boxes live', 'info')
  }, [S.videoRef, S.aiPreviewActive, S.setAiPreviewActive, S.dynKeyframes, S.showToast, orderedPreviewActive, stopOrderedPreview])



  return (<>
    <ToastContainer toasts={S.toasts} />
    <div className="app-container">

      <TopBar
        pickFile={pickFile} loadVideo={loadVideo}
        cg={cg} handleExport={handleExport}
      />

      <ShortcutsModal />

      <VideoRow
        webglCanvasRef={webglCanvasRef} previewRef={previewRef}
        cg={cg} sam3={sam3}
        onReady={onReady} orderedPreviewActive={orderedPreviewActive}
      />

      <TimelineBar
        seekTo={seekTo}
        togglePlay={togglePlay}
      />

      <SharedControls
        jumpToStart={jumpToStart}
        jumpToEnd={jumpToEnd}
        setSpeed={setSpeed}
      />

      <KeyframeStrip
        kfActions={kf}
        interval={kfIntervalStrip} setInterval={setKfIntervalStrip}
        audioLevels={[]}
        previewActive={orderedPreviewActive}
        onTogglePreview={toggleOrderedPreview}
      />

      <DynamicControls
        kf={kf} sc={sc}
        setAspect={setAspect}
        smartStartTracking={smartStartTracking}
        smartCancelTracking={smartCancelTracking}
        toggleAIPreview={toggleAIPreview}
        applyAITimeRange={applyAITimeRange}
        applySmoothPreset={applySmoothPreset}
        applyJitterPreset={applyJitterPreset}
      />

      {cg.gradingPanelOpen && (
        <ColorGradingPanel
          maskMode={cg.maskMode} setMaskMode={cg.setMaskMode}
          yoloModel={cg.yoloModel} setYoloModel={cg.setYoloModel}
          classFilter={cg.classFilter} setClassFilter={cg.setClassFilter}
          sam3TextPrompt={cg.sam3TextPrompt} setSam3TextPrompt={cg.setSam3TextPrompt}
          onGenerateMask={() => {
            const prompts = {}
            if (sam3.sam3Points.length > 0) prompts.points = sam3.sam3Points
            if (cg.sam3TextPrompt) prompts.text = cg.sam3TextPrompt
            cg.generateMask(Object.keys(prompts).length > 0 ? prompts : null)
          }}
          maskLoading={cg.maskLoading}
          hasMask={!!cg.currentMask}
          onClearMask={cg.clearMask}
          sam3Points={sam3.sam3Points}
          onClearSam3Points={sam3.clearPoints}
          fgParams={cg.fgParams} setFgParams={cg.setFgParams}
          bgParams={cg.bgParams} setBgParams={cg.setBgParams}
          globalParams={cg.globalParams} setGlobalParams={cg.setGlobalParams}
          curvesData={cg.curvesData} setCurvesData={cg.setCurvesData}
        />
      )}

      <AITrackerPanel
        isOpen={aiPanelOpen} ct={ct}
        applyTrackerPresetFn={applyTrackerPresetFn}
      />

      <DynamicClips ex={ex} />

      <QualityPanel ce={ce} />

      <ProgressBar />

      <InfoBar />
    </div>
  </>)
}

export default App
