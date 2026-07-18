// ═══════════════════════════════════════════════════════════
// useSaveExport.js — Confirm, Reset, Export Hook
// Ported from DynamicMode dyn_save_export.js
// ═══════════════════════════════════════════════════════════
import { useCallback } from 'react'
import { API_BASE } from '../../utils/core/apiConfig'
import useAppStore from '../../store/useAppStore'

export default function useSaveExport(gradingState = null) {
  const {
    videoRef, canvasRef, videoPath, startTime, endTime,
    dynKeyframes, setDynKeyframes, outputBlocks, setOutputBlocks, dynAspect, dynPreviewZoom, dynClipCount, setDynClipCount,
    currentDynClipNumber, setCurrentDynClipNumber, exportMode,
    v5EasingType, smoothCameraRef, antiJitterRef,
    sceneCuts, setSceneCuts, sceneScanRange, setSceneScanRange,
    expandedKFActiveIdx, setExpandedKFActiveIdx, setActiveOutputBlockId,
    setExpandedKFVisible, showToast, setProgress,
    qualityPreset, resSelect, presetSelect, customCrf, customRes,
    encoderMode, qualityOverrides
  } = useAppStore()

  const getQuality = useCallback(() => ({
    quality_name: qualityPreset, resolution: resSelect,
    preset: presetSelect, crf: parseInt(customCrf),
    custom_resolution: customRes
  }), [qualityPreset, resSelect, presetSelect, customCrf, customRes])

  const getGradingPayload = useCallback(() => {
    if (!gradingState) return null
    return {
      enabled: !!gradingState.gradingPanelOpen,
      mask_mode: gradingState.maskMode,
      yolo_model: gradingState.yoloModel,
      class_filter: gradingState.classFilter,
      sam3_text_prompt: gradingState.sam3TextPrompt,
      mask: gradingState.currentMask || null,
      fg_params: gradingState.fgParams,
      bg_params: gradingState.bgParams,
      global_params: gradingState.globalParams,
      curves: gradingState.curvesData || null,
    }
  }, [gradingState])

  const confirmClip = useCallback(async () => {
    if (!startTime || !endTime) { showToast('⚠️ Timestamps set karo (J/K)', 'error'); return }
    if (dynKeyframes.length === 0) { showToast('⚠️ Kam se kam 1 keyframe add karo (S)', 'error'); return }
    if (!videoPath) { showToast('⚠️ Video load karo!', 'error'); return }
    const canvas = canvasRef.current

    try {
      const res = await fetch(`${API_BASE}/api/save-dynamic-clip`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          clip_number: currentDynClipNumber,
          video_path: videoPath, start_time: startTime, end_time: endTime,
          keyframes: dynKeyframes,
          source_keyframes: dynKeyframes,
          output_blocks: outputBlocks,
          player: { w: canvas?.width || 640, h: canvas?.height || 360 },
          aspect: dynAspect, zoom: dynPreviewZoom || 1.0, quality: getQuality(),
          smooth_enabled: smoothCameraRef.current.enabled,
          smooth_strength: smoothCameraRef.current.strength,
          jitter_enabled: antiJitterRef.current.enabled,
          jitter_deadzone: antiJitterRef.current.deadZone,
          easing: v5EasingType,
          grading: getGradingPayload(),
        })
      })
      const d = await res.json()
      if (d.success) {
        setCurrentDynClipNumber(d.clip_number)
        setDynClipCount(d.total_clips)
        showToast(`Clip #${d.clip_number} saved! (${dynKeyframes.length} KF)`, 'success')
      } else showToast('Confirm failed: ' + d.error, 'error')
    } catch (e) { showToast('Confirm error: ' + e.message, 'error') }
  }, [videoPath, startTime, endTime, dynKeyframes, outputBlocks, dynAspect, dynPreviewZoom, currentDynClipNumber, canvasRef, v5EasingType,
    smoothCameraRef, antiJitterRef, getGradingPayload, getQuality, showToast, setCurrentDynClipNumber, setDynClipCount])

  const resetForNext = useCallback(() => {
    setDynKeyframes([])
    setOutputBlocks([])
    setCurrentDynClipNumber(null)
    setExpandedKFActiveIdx(-1)
    setActiveOutputBlockId(null)
    setSceneCuts([])
    setSceneScanRange(null)
    setExpandedKFVisible(false)
    showToast('Next clip ready — keyframes & scenes cleared', 'info')
  }, [setDynKeyframes, setOutputBlocks, setCurrentDynClipNumber, setExpandedKFActiveIdx, setActiveOutputBlockId, setSceneCuts, setSceneScanRange, setExpandedKFVisible, showToast])

  const clearAllClips = useCallback(async () => {
    if (!videoPath) { showToast('⚠️ Video load karo!', 'error'); return }
    if (!window.confirm('🗑️ Delete ALL saved clips?')) return

    try {
      const res = await fetch(`${API_BASE}/api/clear-dynamic-clips`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: videoPath })
      })
      const d = await res.json()
      if (d.success) {
        setDynClipCount(0); setCurrentDynClipNumber(null); setDynKeyframes([]); setOutputBlocks([]); setActiveOutputBlockId(null)
        showToast('🗑️ All saved clips deleted!', 'success')
      } else showToast('❌ ' + d.error, 'error')
    } catch (e) { showToast('❌ Error: ' + e.message, 'error') }
  }, [videoPath, showToast, setDynClipCount, setCurrentDynClipNumber, setDynKeyframes, setOutputBlocks, setActiveOutputBlockId])

  const processExport = useCallback(async () => {
    if (!videoPath) { showToast('⚠️ Video load karo!', 'error'); return }
    if (dynClipCount === 0 && dynKeyframes.length === 0) { showToast('⚠️ Koi keyframes nahi!', 'error'); return }
    if (dynClipCount === 0 && outputBlocks.length > 0 && !outputBlocks.some((block) => !block.deleted && !block.removed)) {
      showToast('⚠️ No visible output blocks left to export!', 'error')
      return
    }
    const canvas = canvasRef.current

    setProgress({ active: true, pct: 20, label: 'Dynamic reframe export...' })
    try {
      const usesBatch = dynClipCount > 0
      const endpoint = usesBatch ? `${API_BASE}/api/batch-dynamic-export` : `${API_BASE}/api/dynamic-export`
      const body = usesBatch ? {
        video_path: videoPath, mode: exportMode, quality_override: getQuality(),
        encoder_mode: encoderMode === 'gpu' ? (qualityOverrides?.codec === 'h265' ? 'gpu_hevc' : 'gpu_h264') : (encoderMode || 'auto'), quality_overrides: qualityOverrides || {},
        smooth_enabled: smoothCameraRef.current.enabled,
        smooth_strength: smoothCameraRef.current.strength,
        jitter_enabled: antiJitterRef.current.enabled,
        jitter_deadzone: antiJitterRef.current.deadZone,
        easing: v5EasingType,
        grading: getGradingPayload(),
      } : {
        video_path: videoPath, start_time: startTime, end_time: endTime,
        keyframes: dynKeyframes,
        source_keyframes: dynKeyframes,
        output_blocks: outputBlocks,
        player: { w: canvas?.width || 640, h: canvas?.height || 360 },
        aspect: dynAspect, zoom: dynPreviewZoom || 1.0, quality: getQuality(),
        encoder_mode: encoderMode === 'gpu' ? (qualityOverrides?.codec === 'h265' ? 'gpu_hevc' : 'gpu_h264') : (encoderMode || 'auto'), quality_overrides: qualityOverrides || {},
        smooth_enabled: smoothCameraRef.current.enabled,
        smooth_strength: smoothCameraRef.current.strength,
        jitter_enabled: antiJitterRef.current.enabled,
        jitter_deadzone: antiJitterRef.current.deadZone,
        easing: v5EasingType,
        grading: getGradingPayload(),
      }
      const res = await fetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      const d = await res.json()
      setProgress({ active: true, pct: 100, label: d.success ? 'Done!' : 'Failed' })
      if (d.success) {
        showToast(`✅ Export done (${d.encoder_label || 'CPU'}) → ${d.size_mb || '?'}MB`, 'success')
        setDynClipCount(0); setCurrentDynClipNumber(null)
      } else showToast(`❌ ${d.error}`, 'error')
    } catch (e) { showToast('Server error: ' + e.message, 'error') }
    setTimeout(() => setProgress({ active: false, pct: 0, label: '' }), 3000)
  }, [videoPath, startTime, endTime, dynKeyframes, outputBlocks, dynAspect, dynPreviewZoom, dynClipCount, exportMode,
    canvasRef, v5EasingType, smoothCameraRef, antiJitterRef, encoderMode, qualityOverrides,
    getGradingPayload, getQuality, showToast, setProgress, setDynClipCount, setCurrentDynClipNumber])

  return { confirmClip, resetForNext, clearAllClips, processExport, getQuality }
}
