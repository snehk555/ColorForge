/**
 * ═══════════════════════════════════════════════════════
 * useColorGrading — Central hook for all color grading state
 * WebGL pipeline: preview runs in browser GPU (no API calls)
 * Export still uses Colab/backend for final video rendering
 * ═══════════════════════════════════════════════════════
 */
import { useState, useCallback, useEffect } from 'react'
import { fetchMask, startGradeExport, pollGradeStatus } from '../../utils/core/gradingApi'
import useAppStore from '../../store/useAppStore'

const DEFAULT_PARAMS = {
  exposure: 0, brightness: 0, contrast: 0, saturation: 0,
  temperature: 0, tint: 0,
  highlights: 0, shadows: 0, whites: 0, blacks: 0,
  hue_shift: 0, vibrance: 0, sharpen: 0,
  color_boost: 0, midtone_detail: 0,
  vignette: 0, vignette_size: 100, vignette_roundness: 0, vignette_feather: 50, vignette_expos: 0, vignette_high: 50,
  lift: { a: 0, b: 0 },
  gamma_wheel: { a: 0, b: 0 },
  gain: { a: 0, b: 0 },
  // 8-color HSL logic
  hsl_red_num_h: 0, hsl_red_num_s: 0, hsl_red_num_l: 0,
  hsl_orange_num_h: 0, hsl_orange_num_s: 0, hsl_orange_num_l: 0,
  hsl_yellow_num_h: 0, hsl_yellow_num_s: 0, hsl_yellow_num_l: 0,
  hsl_green_num_h: 0, hsl_green_num_s: 0, hsl_green_num_l: 0,
  hsl_cyan_num_h: 0, hsl_cyan_num_s: 0, hsl_cyan_num_l: 0,
  hsl_blue_num_h: 0, hsl_blue_num_s: 0, hsl_blue_num_l: 0,
  hsl_purple_num_h: 0, hsl_purple_num_s: 0, hsl_purple_num_l: 0,
  hsl_magenta_num_h: 0, hsl_magenta_num_s: 0, hsl_magenta_num_l: 0,
}

export default function useColorGrading({ remoteUrl, cloudMode, driveVideoPath } = {}) {
  const {
    videoPath, showToast, videoRef, startTime, endTime, qualityPreset, encoderMode, qualityOverrides
  } = useAppStore()

  // Panel
  const [gradingPanelOpen, setGradingPanelOpen] = useState(false)

  // Mask
  const [maskMode, setMaskMode] = useState('yolo')
  const [yoloModel, setYoloModel] = useState('nano-seg')
  const [classFilter, setClassFilter] = useState('')
  const [sam3TextPrompt, setSam3TextPrompt] = useState('')
  const [currentMask, setCurrentMask] = useState(null)
  const [maskDataUrl, setMaskDataUrl] = useState(null)
  const [maskLoading, setMaskLoading] = useState(false)

  // Grading params (WebGL reads these directly as uniforms)
  const [fgParams, setFgParams] = useState({ ...DEFAULT_PARAMS })
  const [bgParams, setBgParams] = useState({ ...DEFAULT_PARAMS })
  const [globalParams, setGlobalParams] = useState({ ...DEFAULT_PARAMS })

  // Curves
  const [curvesData, setCurvesData] = useState(null)

  // Export state
  const [exportLoading, setExportLoading] = useState(false)
  const [exportJobId, setExportJobId] = useState(null)
  const [exportProgress, setExportProgress] = useState(0)
  const [exportMessage, setExportMessage] = useState('')

  const toggleGrading = useCallback(() => {
    setGradingPanelOpen(v => !v)
  }, [])

  // Generate mask
  const generateMask = useCallback(async (sam3Prompts = null) => {
    if (!videoPath) {
      showToast?.('⚠️ Load a video first!', 'error')
      return
    }
    setMaskLoading(true)
    try {
      const time = videoRef?.current?.currentTime || 0
      const body = {
        videoPath: videoPath,
        time,
        mode: maskMode,
        yoloConfig: { model_name: yoloModel, class_ids: classFilter ? [parseInt(classFilter)] : null },
      }
      // SAM3 prompts
      if (maskMode === 'sam3' || maskMode === 'hybrid') {
        const prompts = {}
        if (sam3Prompts?.points?.length > 0) prompts.points = sam3Prompts.points
        if (sam3TextPrompt) prompts.text = sam3TextPrompt
        body.sam3Prompts = prompts
        body.sam3Config = { model_name: 'sam3' }
      }
      const result = await fetchMask({ ...body, remoteUrl: remoteUrl || null })
      if (result.success) {
        setCurrentMask(result.mask)
        setMaskDataUrl(`data:image/png;base64,${result.mask}`)
        showToast?.(`✅ Mask generated (${maskMode}) — ${result.detections?.length || 0} objects`, 'success')
      } else {
        showToast?.(`❌ Mask failed: ${result.error}`, 'error')
      }
    } catch (e) {
      showToast?.(`❌ Mask error: ${e.message}`, 'error')
    }
    setMaskLoading(false)
  }, [videoPath, showToast, videoRef, maskMode, yoloModel, classFilter, sam3TextPrompt, remoteUrl])

  const clearMask = useCallback(() => {
    setCurrentMask(null)
    setMaskDataUrl(null)
    showToast?.('🗑️ Mask cleared', 'info')
  }, [showToast])

  const loadGradingState = useCallback((savedState = null) => {
    const nextState = savedState || {}
    const nextMask = nextState.mask || null
    setGradingPanelOpen(!!nextState.enabled)
    setMaskMode(nextState.mask_mode || 'yolo')
    setYoloModel(nextState.yolo_model || 'nano-seg')
    setClassFilter(nextState.class_filter || '')
    setSam3TextPrompt(nextState.sam3_text_prompt || '')
    setCurrentMask(nextMask)
    setMaskDataUrl(nextMask ? `data:image/png;base64,${nextMask}` : null)
    setFgParams({ ...DEFAULT_PARAMS, ...(nextState.fg_params || {}) })
    setBgParams({ ...DEFAULT_PARAMS, ...(nextState.bg_params || {}) })
    setGlobalParams({ ...DEFAULT_PARAMS, ...(nextState.global_params || {}) })
    setCurvesData(nextState.curves || null)
  }, [])

  // ═── EXPORT GRADED VIDEO (uses Colab/backend — unchanged) ──═
  const exportGradedVideo = useCallback(async () => {
    if (!videoPath) {
      showToast?.('⚠️ Load a video first!', 'error')
      return
    }
    setExportLoading(true)
    setExportProgress(0)
    setExportMessage('Starting export...')
    try {
      const exportParams = {
        video_path: videoPath,
        start_time: Number(startTime || 0),
        end_time: Number(endTime || 0),
        mask: currentMask,
        mask_mode: maskMode,
        mask_config: {
          model_name: yoloModel,
          class_ids: classFilter ? [parseInt(classFilter)] : [0],
          conf_threshold: 0.35,
          mask_interval: 5,
          text_prompt: sam3TextPrompt || 'person',
        },
        fg_params: { ...fgParams, curves: curvesData },
        bg_params: bgParams,
        global_params: { ...globalParams, curves: curvesData },
        quality: { quality_name: qualityPreset || 'high' },
        encoder_mode: encoderMode === 'gpu'
          ? ((qualityOverrides?.codec === 'h265') ? 'gpu_hevc' : 'gpu_h264')
          : (encoderMode || 'auto'),
        quality_overrides: qualityOverrides || {},
        remoteUrl: remoteUrl || null,
      }
      // ═══ Route Drive video path to Colab ═══
      if (remoteUrl && cloudMode === 'drive' && driveVideoPath) {
        exportParams.cloudVideoPath = driveVideoPath
      }
      const result = await startGradeExport(exportParams)
      if (!result.success) {
        showToast?.(`❌ Export failed: ${result.error}`, 'error')
        setExportLoading(false)
        return
      }
      setExportJobId(result.job_id)
      showToast?.(`🎬 Export started on ${result.device} [${result.job_id}]`, 'success')

      // Poll progress
      const pollInterval = setInterval(async () => {
        try {
          const status = await pollGradeStatus(result.job_id)
          if (!status.success) return
          setExportProgress(status.progress || 0)
          setExportMessage(status.message || `${status.progress}%`)
          if (status.status === 'done') {
            clearInterval(pollInterval)
            setExportLoading(false)
            setExportProgress(100)
            showToast?.(`✅ Export complete: ${status.output_path}`, 'success')
          } else if (status.status === 'failed') {
            clearInterval(pollInterval)
            setExportLoading(false)
            showToast?.(`❌ Export failed: ${status.error}`, 'error')
          }
        } catch {
          // Ignore polling errors
        }
      }, 1000)
    } catch (e) {
      showToast?.(`❌ Export error: ${e.message}`, 'error')
      setExportLoading(false)
    }
  }, [videoPath, startTime, endTime, currentMask, maskMode, fgParams, bgParams, globalParams, curvesData, qualityPreset, encoderMode, qualityOverrides, remoteUrl, cloudMode, driveVideoPath, yoloModel, classFilter, sam3TextPrompt, showToast])

  return {
    gradingPanelOpen, toggleGrading,
    maskMode, setMaskMode,
    yoloModel, setYoloModel,
    classFilter, setClassFilter,
    sam3TextPrompt, setSam3TextPrompt,
    currentMask, maskDataUrl, maskLoading,
    generateMask, clearMask,
    fgParams, setFgParams,
    bgParams, setBgParams,
    globalParams, setGlobalParams,
    curvesData, setCurvesData,
    loadGradingState,
    // Export
    exportGradedVideo, exportLoading, exportProgress, exportMessage,
  }
}
