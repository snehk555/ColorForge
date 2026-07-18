// ═══════════════════════════════════════════════════════════
// useCloudExport.js — Cloud GPU Export Hook
// Ported from DynamicMode dyn_cloud_export.js
// ═══════════════════════════════════════════════════════════
import { useState, useCallback, useRef } from 'react'
import { API_BASE } from '../../utils/core/apiConfig'
import useAppStore from '../../store/useAppStore'

export default function useCloudExport(gradingState = null) {
  const {
    dynKeyframes, outputBlocks, dynAspect, canvasRef, startTime, endTime, v5EasingType,
    smoothCameraRef, antiJitterRef, videoPath, exportMode, dynClipCount,
    currentDynClipNumber, showToast, setProgress, setDynClipCount, setCurrentDynClipNumber,
    resSelect, qualityPreset
  } = useAppStore()

  const [exportJobId, setExportJobId] = useState(null)
  const [gpuExportVisible, setGpuExportVisible] = useState(false)
  const [gpuEngine, setGpuEngine] = useState('cloud')
  const [gpuCodec, setGpuCodec] = useState('h264')
  const [gpuQuality, setGpuQuality] = useState('high')
  const [gpuSaveTo, setGpuSaveTo] = useState('drive')
  const [gpuDriveFolder, setGpuDriveFolder] = useState('FrameRiot_Exports')
  const [gpuExportVideoPath, setGpuExportVideoPath] = useState('')
  const pollRef = useRef(null)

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

  const getGPUExportConfig = useCallback((extraConfig = {}) => ({
    hardware_mode: gpuEngine, codec: gpuCodec, quality_name: gpuQuality,
    resolution: resSelect || '1080p', save_to: gpuSaveTo, drive_folder: gpuDriveFolder,
    keyframes: dynKeyframes,
    source_keyframes: dynKeyframes,
    output_blocks: outputBlocks,
    player: { w: canvasRef.current?.width || 640, h: canvasRef.current?.height || 360 },
    aspect: dynAspect, start_time: startTime || null, end_time: endTime || null,
    easing: v5EasingType,
    smooth_enabled: smoothCameraRef.current?.enabled || false,
    smooth_strength: smoothCameraRef.current?.strength || 0.85,
    jitter_enabled: antiJitterRef.current?.enabled || false,
    jitter_deadzone: antiJitterRef.current?.deadZone || 3,
    grading: getGradingPayload(),
    video_source: 'drive', video_path: gpuExportVideoPath,
    ...extraConfig,
  }), [gpuEngine, gpuCodec, gpuQuality, gpuSaveTo, gpuDriveFolder,
    dynKeyframes, outputBlocks, dynAspect, canvasRef, startTime, endTime, v5EasingType,
    smoothCameraRef, antiJitterRef, gpuExportVideoPath, resSelect, getGradingPayload])

  const startSmartExport = useCallback(async (remoteUrl, extraConfig = {}) => {
    const config = getGPUExportConfig(extraConfig)
    const usesBatch = dynClipCount > 0
    const missingRange = config.start_time === null || config.start_time === '' || config.end_time === null || config.end_time === ''
    if (!usesBatch && (!config.keyframes || config.keyframes.length === 0)) { showToast('⚠️ No keyframes!', 'error'); return }
    if (!usesBatch && config.output_blocks?.length > 0 && !config.output_blocks.some((block) => !block.deleted && !block.removed)) {
      showToast('⚠️ No visible output blocks left!', 'error')
      return
    }
    if (!usesBatch && missingRange && (!config.output_blocks || config.output_blocks.length === 0)) { showToast('⚠️ Set Start/End time', 'error'); return }
    if (config.hardware_mode !== 'local' && !remoteUrl) { showToast('❌ Paste Cloud GPU URL!', 'error'); return }

    setProgress({ active: true, pct: 5, label: '☁️ Starting GPU export...' })
    try {
      const endpoint = usesBatch ? `${API_BASE}/api/smart-batch-export` : `${API_BASE}/api/smart-export`
      const body = usesBatch
        ? { remote_url: remoteUrl, video_path: videoPath, mode: exportMode, config }
        : { hardware_mode: config.hardware_mode, remote_url: remoteUrl, config }
      const res = await fetch(endpoint, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      })
      const d = await res.json()
      if (!d.success) { showToast(`❌ Export failed: ${d.error}`, 'error'); return }
      if (d.route === 'local') {
        showToast(`💻 ${d.message} — using local export`, 'info')
        setProgress({ active: false, pct: 0, label: '' })
        return { type: 'local_fallback' }
      }

      setExportJobId(d.job_id)
      showToast(`☁️ Cloud GPU export started`, 'info')
      pollExportJob(d.job_id)
    } catch (e) { showToast(`❌ Export error: ${e.message}`, 'error') }
  }, [dynClipCount, exportMode, getGPUExportConfig, showToast, setProgress, videoPath])

  const pollExportJob = useCallback((jobId) => {
    if (pollRef.current) clearInterval(pollRef.current)
    pollRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${API_BASE}/api/cloud-export-status/${jobId}`)
        const d = await res.json()
        if (!d.success) return
        setProgress({ active: true, pct: d.progress || 0, label: d.message || `Exporting... ${d.progress}%` })
        if (d.status === 'done' || d.status === 'error' || d.status === 'cancelled') {
          clearInterval(pollRef.current); pollRef.current = null
          if (d.status === 'done') showToast(`✅ GPU Export done!`, 'success')
          else showToast(`❌ GPU Export: ${d.message}`, 'error')
          setExportJobId(null)
          setTimeout(() => setProgress({ active: false, pct: 0, label: '' }), 3000)
        }
      } catch (e) { /* retry */ }
    }, 1000)
  }, [showToast, setProgress])

  const attachExportJob = useCallback((jobId, message = '☁️ Cloud GPU export started') => {
    setExportJobId(jobId)
    showToast(message, 'info')
    pollExportJob(jobId)
  }, [pollExportJob, showToast])

  const cancelExport = useCallback(async () => {
    if (!exportJobId) return
    if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null }
    try { await fetch(`${API_BASE}/api/cloud-export-cancel/${exportJobId}`, { method: 'POST' }) } catch (e) { /* ignore */ }
    showToast('🛑 GPU export cancelled', 'warning')
    setExportJobId(null)
    setProgress({ active: false, pct: 0, label: '' })
  }, [exportJobId, showToast, setProgress])

  return {
    exportJobId, gpuExportVisible, setGpuExportVisible,
    gpuEngine, setGpuEngine, gpuCodec, setGpuCodec,
    gpuQuality, setGpuQuality, gpuSaveTo, setGpuSaveTo,
    gpuDriveFolder, setGpuDriveFolder, gpuExportVideoPath, setGpuExportVideoPath,
    startSmartExport, cancelExport, getGPUExportConfig, attachExportJob
  }
}
