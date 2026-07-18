// ═══════════════════════════════════════════════════════════
// useSceneDetect.js — Scene Detection Hook
// Ported from DynamicMode dyn_scene_detect.js
// ═══════════════════════════════════════════════════════════
import { useCallback } from 'react'
import { apiUrl } from '../../utils/core/apiConfig'
import useAppStore from '../../store/useAppStore'

export default function useSceneDetect() {
  const {
    videoRef, canvasRef, videoPath, startTime, dynCropBox, setDynCropBox,
    dynKeyframes, setDynKeyframes, dynAspect, sceneCuts, setSceneCuts,
    sceneScanRange, setSceneScanRange, showToast, setExpandedKFVisible,
    setEndTime
  } = useAppStore()

  const scanScenes = useCallback(async (sensitivity = 'medium', scanDuration = 0) => {
    if (!videoPath) { showToast('Video load karo!', 'error'); return }
    const video = videoRef.current

    const jVal = parseFloat(startTime)
    const baseT = isNaN(jVal) ? video.currentTime : jVal
    const realDuration = (scanDuration === 0 || isNaN(scanDuration)) ? video.duration : scanDuration
    const chunkStart = Math.max(0, baseT - 2)
    const chunkEnd = Math.min(video.duration, baseT + realDuration)

    if (sceneScanRange && chunkStart >= sceneScanRange.start && chunkEnd <= sceneScanRange.end && sceneCuts.length > 0) {
      showToast(`Scene data already loaded (${sceneCuts.length} cuts)`, 'info')
      return
    }

    const thresholdMap = { low: 40, medium: 27, high: 15 }
    const threshold = thresholdMap[sensitivity] || 27

    showToast(`Scanning scenes (${sensitivity})...`, 'info')

    try {
      const res = await fetch(apiUrl('/api/detect-scenes'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          video_path: videoPath, current_time: baseT,
          chunk_back_sec: baseT - chunkStart,
          chunk_forward_sec: chunkEnd - baseT,
          threshold
        })
      })
      const d = await res.json()
      if (d.success) {
        setSceneCuts(d.scenes || [])
        setSceneScanRange({ start: chunkStart, end: chunkEnd })
        showToast(`Found ${(d.scenes || []).length} scene cuts`, 'success')
      } else showToast('Scene scan failed: ' + d.error, 'error')
    } catch (e) { showToast('Scene scan error: ' + e.message, 'error') }
  }, [videoPath, videoRef, startTime, sceneScanRange, sceneCuts, setSceneCuts, setSceneScanRange, showToast])

  const snapToNearestCut = useCallback(async () => {
    const video = videoRef.current
    if (!video) return
    video.pause()
    if (sceneCuts.length === 0) { await scanScenes(); return }

    const t = video.currentTime
    let nearest = sceneCuts[0], minDist = Math.abs(t - sceneCuts[0])
    sceneCuts.forEach(sc => { const d = Math.abs(t - sc); if (d < minDist) { minDist = d; nearest = sc } })
    if (minDist < 10.0) {
      video.currentTime = nearest
      showToast(`Snapped to scene cut @${nearest.toFixed(1)}s`, 'success')
    } else showToast('No scene cut within 10s', 'info')
  }, [videoRef, sceneCuts, scanScenes, showToast])

  const sceneCutsToKeyframes = useCallback(async (kfDuration = 0) => {
    const video = videoRef.current
    if (sceneCuts.length === 0) { await scanScenes(); if (sceneCuts.length === 0) return }

    const jVal = parseFloat(startTime)
    const startT = isNaN(jVal) ? video.currentTime : jVal
    const endT = (kfDuration === 0 || isNaN(kfDuration)) ? video.duration : startT + kfDuration
    const cutsInRange = sceneCuts.filter(t => t >= startT && t <= endT)
    if (cutsInRange.length === 0) { showToast('No scene cuts in range', 'info'); return }

    const canvas = canvasRef.current
    let box = dynCropBox
    if (!box && canvas) {
      const bh = canvas.height, bw = bh * (dynAspect || 0.5625)
      box = { x: (canvas.width - bw) / 2, y: 0, w: bw, h: bh }
      setDynCropBox(box)
    }
    const snapBox = { x: Math.round(box.x), y: Math.round(box.y), w: Math.round(box.w), h: Math.round(box.h) }

    setDynKeyframes(prev => {
      const kfList = [...prev]
      let added = 0
      const hasStart = kfList.some(kf => Math.abs(kf.time - startT) < 0.05)
      if (!hasStart) { kfList.push({ time: parseFloat(startT.toFixed(3)), box: { ...snapBox }, type: 'hold', source: 'scene' }); added++ }
      cutsInRange.forEach(cutTime => {
        const exists = kfList.some(kf => Math.abs(kf.time - cutTime) < 0.05)
        if (!exists) { kfList.push({ time: parseFloat(cutTime.toFixed(3)), box: { ...snapBox }, type: 'hold', source: 'scene' }); added++ }
      })
      kfList.sort((a, b) => a.time - b.time)
      showToast(`Scene→KF: ${added} keyframes from ${cutsInRange.length} cuts`, 'success')
      return kfList
    })

    setEndTime(endT.toFixed(2))
    setExpandedKFVisible(true)
  }, [videoRef, canvasRef, startTime, sceneCuts, dynCropBox, setDynCropBox, dynAspect, setDynKeyframes, setEndTime, setExpandedKFVisible, scanScenes, showToast])

  return { scanScenes, snapToNearestCut, sceneCutsToKeyframes }
}
