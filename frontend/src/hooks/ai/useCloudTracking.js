// ═══════════════════════════════════════════════════════════
// useCloudTracking.js — Google Drive Cloud GPU Tracking Hook
// Only Drive mode — the most reliable cloud method
// ═══════════════════════════════════════════════════════════
import { useState, useCallback, useRef } from 'react'
import { API_BASE } from '../../utils/core/apiConfig'
import useAppStore from '../../store/useAppStore'

export default function useCloudTracking() {
  const {
    setDynKeyframes, setDynCropBox, showToast, setProgress, setAiGhostBox
  } = useAppStore()

  const [cloudJobId, setCloudJobId] = useState(null)
  const [cloudMode, setCloudMode] = useState('drive') // Drive-only mode
  const [useRemoteGpu, setUseRemoteGpu] = useState(false)
  const [remoteGpuUrl, setRemoteGpuUrl] = useState('')
  const [driveVideoPath, setDriveVideoPath] = useState('')
  const [driveVideoList, setDriveVideoList] = useState([])
  const [isFetchingDriveList, setIsFetchingDriveList] = useState(false)
  const cloudPollRef = useRef(null)
  const statusEndpointRef = useRef(null)

  const getCloudMode = useCallback(() => {
    if (!useRemoteGpu) return null
    return cloudMode
  }, [useRemoteGpu, cloudMode])

  const startCloudTracking = useCallback(async (videoPath, startTime, endTime, initBox, playerSize, modelName, config) => {
    if (!remoteGpuUrl) { showToast('❌ Paste Cloud GPU URL first!', 'error'); return false }
    if (!driveVideoPath) { showToast('❌ Enter Drive video path!', 'error'); return false }

    const trackConfig = { ...config, model_name: modelName, init_bbox: initBox, player_size: playerSize, start_time: startTime, end_time: endTime }

    try {
      const res = await fetch(`${API_BASE}/api/cloud-track-drive`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ remote_url: remoteGpuUrl, drive_path: driveVideoPath, start_time: startTime, end_time: endTime, config: trackConfig })
      })
      const d = await res.json()
      if (d.success) {
        setCloudJobId(d.job_id)
        statusEndpointRef.current = '/api/cloud-drive-status/'
        pollCloudJob('/api/cloud-drive-status/', d.job_id)
        setProgress({ active: true, pct: 5, label: '☁️ Cloud Drive tracking...' })
        return true
      } else { showToast(`❌ Cloud Drive failed: ${d.error}`, 'error'); return false }
    } catch (e) { showToast(`❌ Cloud Drive error: ${e.message}`, 'error'); return false }
  }, [remoteGpuUrl, driveVideoPath, showToast, setProgress])

  const pollCloudJob = useCallback((statusEndpoint, jobId) => {
    if (cloudPollRef.current) clearInterval(cloudPollRef.current)
    cloudPollRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${API_BASE}${statusEndpoint}${jobId}`)
        const d = await res.json()
        if (!d.success) return
        setProgress({ active: true, pct: d.progress || 0, label: d.message || `Cloud processing... ${d.progress}%` })
        if (d.live_box) setAiGhostBox(d.live_box)

        if (d.status === 'done' || d.status === 'error' || d.status === 'cancelled') {
          clearInterval(cloudPollRef.current); cloudPollRef.current = null
          if (d.status === 'done' && d.keyframes?.length > 0) {
            setDynKeyframes(prev => {
              const merged = [...prev.filter(kf => kf.source === 'manual')]
              d.keyframes.forEach(kf => {
                const tooClose = merged.some(mk => Math.abs(mk.time - kf.time) < 0.5)
                if (!tooClose) merged.push(kf)
              })
              merged.sort((a, b) => a.time - b.time)
              return merged
            })
            if (d.keyframes.length > 0) setDynCropBox({ ...d.keyframes[0].box })
            showToast(`✅ Cloud done! ${d.keyframes.length} KF`, 'success')
          } else if (d.status !== 'done') showToast(`❌ Cloud: ${d.message}`, 'error')
          setCloudJobId(null)
          setTimeout(() => setProgress({ active: false, pct: 0, label: '' }), 2000)
        }
      } catch (e) { /* retry */ }
    }, 500)
  }, [setProgress, setAiGhostBox, setDynKeyframes, setDynCropBox, showToast])

  const listDriveVideos = useCallback(async () => {
    if (!remoteGpuUrl) { showToast('❌ Paste Cloud GPU URL first!', 'error'); return }
    setIsFetchingDriveList(true)
    try {
      const res = await fetch(`${API_BASE}/api/cloud-drive-list`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ remote_url: remoteGpuUrl })
      })
      const d = await res.json()
      if (d.success && d.videos) setDriveVideoList(d.videos)
      else showToast(`❌ ${d.error || 'Failed'}`, 'error')
    } catch (e) { showToast(`❌ ${e.message}`, 'error') }
    setIsFetchingDriveList(false)
  }, [remoteGpuUrl, showToast])

  const cancelCloudJob = useCallback(async () => {
    if (!cloudJobId) return
    if (cloudPollRef.current) { clearInterval(cloudPollRef.current); cloudPollRef.current = null }
    const cancelUrl = statusEndpointRef.current?.includes('drive')
      ? `${API_BASE}/api/cloud-drive-cancel/${cloudJobId}`
      : `${API_BASE}/api/cloud-job-cancel/${cloudJobId}`
    try { await fetch(cancelUrl, { method: 'POST' }) } catch (e) { /* ignore */ }
    showToast('🛑 Cloud tracking cancelled', 'info')
    setCloudJobId(null)
  }, [cloudJobId, showToast])

  return {
    cloudJobId, cloudMode, setCloudMode, useRemoteGpu, setUseRemoteGpu,
    remoteGpuUrl, setRemoteGpuUrl, driveVideoPath, setDriveVideoPath,
    driveVideoList, isFetchingDriveList, startCloudTracking, listDriveVideos, cancelCloudJob, getCloudMode
  }
}
