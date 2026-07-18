// ═══════════════════════════════════════════════════════════
// FRAME_STEP.JS — Frame-Accurate Stepping
// Ported from DynamicMode dyn_frame_step.js
// ═══════════════════════════════════════════════════════════

export function frameStep(video, fps, direction) {
  if (!video || video.readyState < 2) return
  video.pause()
  const step = 1 / (fps || 30)
  video.currentTime = Math.max(0, video.currentTime + (direction * step))
}
