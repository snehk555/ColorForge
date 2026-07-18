// ═══════════════════════════════════════════════════════════
// VIDEO_FPS.JS — Fetch Video FPS from Backend
// Ported from DynamicMode dyn_video_fps.js
// ═══════════════════════════════════════════════════════════

import { apiUrl } from '../core/apiConfig'

export async function fetchVideoFPS(videoPath) {
  try {
    const res = await fetch(apiUrl('/api/video-fps'), {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ video_path: videoPath })
    })
    const d = await res.json()
    if (d.fps) return d.fps
  } catch (e) { console.warn('Could not fetch FPS, using default 30') }
  return 30
}
