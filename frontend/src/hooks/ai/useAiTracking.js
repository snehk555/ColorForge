// ═══════════════════════════════════════════════════════════
// useAiTracking.js — AI Subject Tracker Hook
// Ported from DynamicMode dyn_ai_tracking.js
// ═══════════════════════════════════════════════════════════
import { useCallback, useRef } from 'react'
import { API_BASE } from '../../utils/core/apiConfig'
import useAppStore from '../../store/useAppStore'

export default function useAiTracking({ onGpuBadgeUpdate } = {}) {
  const {
    videoRef, canvasRef, dynCropBox, setDynCropBox, dynKeyframes, setDynKeyframes,
    videoPath, startTime, endTime, showToast, setProgress,
    aiTrackingJobId, setAiTrackingJobId, setAiGhostBox, dynAspect
  } = useAppStore()

  const pollTimerRef = useRef(null)

  const startTracking = useCallback(async (modelName = 'nano-seg', trackDuration = 0, config = {}) => {
    const video = videoRef.current
    const canvas = canvasRef.current
    if (!videoPath) { showToast('⚠️ Video load karo!', 'error'); return }
    if (!dynCropBox) { showToast('⚠️ Pehle crop box banao!', 'error'); return }
    if (!video || video.readyState < 2) { showToast('⚠️ Video ready nahi hai', 'error'); return }

    let st = parseFloat(startTime) || 0, et = parseFloat(endTime) || 0
    const hasJ = startTime !== '', hasK = endTime !== ''

    if (hasJ && hasK && et > st) {
      showToast(`📍 Tracking J→K: ${st.toFixed(1)}s → ${et.toFixed(1)}s`, 'info')
    } else if (hasJ && !hasK) {
      const dur = trackDuration > 0 ? trackDuration : 60
      et = Math.min(video.duration || st + dur, st + dur)
    } else if (!hasJ && hasK) {
      const dur = trackDuration > 0 ? trackDuration : 60
      st = Math.max(0, et - dur)
    } else {
      st = Math.max(0, video.currentTime)
      const dur = trackDuration > 0 ? trackDuration : 60
      et = Math.min(video.duration || st + dur, st + dur)
    }

    const initBox = { x: Math.round(dynCropBox.x), y: Math.round(dynCropBox.y), w: Math.round(dynCropBox.w), h: Math.round(dynCropBox.h) }
    const playerSize = { w: canvas.width, h: canvas.height }

    setProgress({ active: true, pct: 5, label: `Starting AI tracking (${modelName})...` })
    showToast(`🎯 AI Tracking started! Model: ${modelName}`, 'info')

    try {
      const res = await fetch(`${API_BASE}/api/track-subject`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          video_path: videoPath, start_time: st, end_time: et,
          init_bbox: initBox, player_size: playerSize, model_name: modelName,
          track_duration: trackDuration > 0 ? trackDuration : null, config
        })
      })
      const d = await res.json()
      if (d.success) {
        setAiTrackingJobId(d.job_id)
        showToast(`🎯 Job ${d.job_id} [${d.engine}] started`, 'info')
        pollStatus(d.job_id)
      } else { showToast('❌ Track failed: ' + d.error, 'error'); setProgress({ active: false, pct: 0, label: '' }) }
    } catch (e) { showToast('❌ Server error: ' + e.message, 'error'); setProgress({ active: false, pct: 0, label: '' }) }
  }, [videoRef, canvasRef, dynCropBox, videoPath, startTime, endTime, showToast, setProgress, setAiTrackingJobId])

  const pollStatus = useCallback((jobId) => {
    pollTimerRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${API_BASE}/api/track-status`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ job_id: jobId })
        })
        const d = await res.json()

        if (d.status === 'running') {
          setProgress({ active: true, pct: d.progress || 0, label: d.message || 'Tracking...' })
          if (d.live_box) {
            setAiGhostBox(d.live_box)
          }
          // Don't clear ghost box to null during running — prevents flicker

          if (d.live_timestamp > 0 && videoRef.current) {
            videoRef.current.currentTime = d.live_timestamp;
          }

          // Live GPU badge: show device info + FPS during tracking
          if (d.stats && onGpuBadgeUpdate) {
            const dev = d.stats.device?.toUpperCase() || 'CPU'
            const frames = d.stats.total_frames || 0
            const timeSec = d.stats.time_taken || 1
            const liveFps = (frames / timeSec).toFixed(0)
            onGpuBadgeUpdate(`🖥️ ${dev} (${liveFps}fps)`)
          }

          if (d.keyframes && d.keyframes.length > 0) {
            setDynKeyframes(prev => {
              if (d.keyframes.length > prev.length) {
                const merged = [...prev]
                for (let i = prev.length; i < d.keyframes.length; i++) merged.push(d.keyframes[i])
                return merged
              }
              return prev
            })
          }
        } else if (d.status === 'done') {
          clearInterval(pollTimerRef.current)
          setProgress({ active: true, pct: 100, label: d.message || 'Done!' })
          loadTrackingResults(d)
          showToast(`✅ AI Tracking done! ${d.keyframes?.length || 0} keyframes`, 'success')
          if (d.stats && onGpuBadgeUpdate) {
            const devName = d.stats.device?.toUpperCase() || 'CPU'
            const fps = ((d.stats.total_frames || 0) / (d.stats.time_taken || 1)).toFixed(1)
            onGpuBadgeUpdate(`🖥️ ${devName} (${fps}fps)`)
          } else if (onGpuBadgeUpdate) {
            onGpuBadgeUpdate(null) // trigger re-fetch of device status
          }
          setAiTrackingJobId(null); setAiGhostBox(null)
          setTimeout(() => setProgress({ active: false, pct: 0, label: '' }), 2000)
        } else if (d.status === 'auto_paused') {
          clearInterval(pollTimerRef.current)
          if (d.keyframes?.length > 0) loadTrackingResults(d)
          showToast('⚠️ TARGET LOST! Fix box & press Track to resume.', 'error')
          setAiTrackingJobId(null); setAiGhostBox(null)
          setProgress({ active: false, pct: 0, label: '' })
          if (onGpuBadgeUpdate) onGpuBadgeUpdate(null)
        } else {
          clearInterval(pollTimerRef.current)
          if (d.status === 'cancelled' && d.keyframes?.length > 0) loadTrackingResults(d)
          showToast(`❌ Tracking ${d.status}: ${d.message}`, 'error')
          setAiTrackingJobId(null); setAiGhostBox(null)
          setProgress({ active: false, pct: 0, label: '' })
          if (onGpuBadgeUpdate) onGpuBadgeUpdate(null)
        }
      } catch (e) { console.error('[AI-TRACKER] Poll error:', e) }
    }, 150)
  }, [setProgress, setAiGhostBox, setDynKeyframes, showToast, setAiTrackingJobId])

  const loadTrackingResults = useCallback((data) => {
    if (!data.keyframes || data.keyframes.length === 0) return
    setDynKeyframes(prev => {
      const existingManual = prev.filter(kf => kf.source === 'manual')
      const merged = [...existingManual]
      data.keyframes.forEach(aiKf => {
        const tooClose = existingManual.some(mk => Math.abs(mk.time - aiKf.time) < 0.5)
        if (!tooClose) {
          merged.push({ time: aiKf.time, box: aiKf.box, type: aiKf.type || 'hold', source: aiKf.source || 'ai', confidence: aiKf.confidence || 1.0 })
        }
      })
      merged.sort((a, b) => a.time - b.time)
      return merged
    })
    if (data.keyframes.length > 0) setDynCropBox({ ...data.keyframes[0].box })
  }, [setDynKeyframes, setDynCropBox])

  const cancelTracking = useCallback(async () => {
    if (!aiTrackingJobId) { showToast('No tracking job running', 'info'); return }
    try {
      await fetch(`${API_BASE}/api/track-cancel`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_id: aiTrackingJobId })
      })
      showToast('🛑 Tracking cancelled', 'info')
    } catch (e) { /* ignore */ }
    clearInterval(pollTimerRef.current)
    setAiTrackingJobId(null); setAiGhostBox(null)
    setProgress({ active: false, pct: 0, label: '' })
  }, [aiTrackingJobId, showToast, setAiTrackingJobId, setAiGhostBox, setProgress])

  return { startTracking, cancelTracking, loadTrackingResults }
}
