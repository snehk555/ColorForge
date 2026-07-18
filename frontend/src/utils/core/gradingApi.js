/**
 * ═══════════════════════════════════════════════════════
 * gradingApi — API helpers for color grading endpoints
 * Preview is now handled by WebGL (no API needed)
 * Export + Mask APIs remain for Colab/backend processing
 * ═══════════════════════════════════════════════════════
 */
import { API_BASE } from './apiConfig'

const API = API_BASE

/**
 * Generate mask for a video frame.
 */
export async function fetchMask({ videoPath, time, mode, yoloConfig, sam3Config, sam3Prompts, remoteUrl }) {
  const res = await fetch(`${API}/api/mask-frame`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      video_path: videoPath,
      time,
      mode,
      yolo_config: yoloConfig,
      sam3_config: sam3Config,
      sam3_prompts: sam3Prompts,
      remote_url: remoteUrl || null,
    }),
  })
  return res.json()
}

/**
 * Interactive SAM3 prompt (dots/boxes).
 */
export async function fetchSam3Prompt({ videoPath, time, points, boxes, modelName }) {
  const res = await fetch(`${API}/api/sam3-prompt`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      video_path: videoPath,
      time,
      points,
      boxes,
      model_name: modelName,
    }),
  })
  return res.json()
}

/**
 * Start graded export (supports cloud forwarding via remoteUrl).
 */
export async function startGradeExport(params) {
  const body = { ...params }
  if (params.remoteUrl) {
    body.remote_url = params.remoteUrl
    delete body.remoteUrl
  }
  // Pass cloud video path so Colab uses Drive path instead of local E:/ path
  if (params.cloudVideoPath) {
    body.cloud_video_path = params.cloudVideoPath
    delete body.cloudVideoPath
  }
  const res = await fetch(`${API}/api/grade-export`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  return res.json()
}

/**
 * Poll grading export job status.
 */
export async function pollGradeStatus(jobId) {
  const res = await fetch(`${API}/api/grade-status?job_id=${jobId}`)
  return res.json()
}
