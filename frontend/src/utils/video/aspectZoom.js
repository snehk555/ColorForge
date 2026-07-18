// ═══════════════════════════════════════════════════════════
// ASPECT_ZOOM.JS — Aspect Ratio & Zoom Helpers
// Ported from DynamicMode dyn_aspect_zoom.js
// ═══════════════════════════════════════════════════════════

export const ASPECT_MAP = { '9:16': 9 / 16, '4:5': 4 / 5, '1:1': 1 }

export function getAspectValue(preset) {
  return ASPECT_MAP[preset] || 9 / 16
}

export function recalcBoxForAspect(cropBox, aspect, canvasW, canvasH) {
  if (!cropBox) return cropBox
  const box = { ...cropBox }
  box.w = box.h * aspect
  if (box.w > canvasW) {
    box.w = canvasW * 0.9
    box.h = box.w / aspect
  }
  box.x = (canvasW - box.w) / 2
  box.y = (canvasH - box.h) / 2
  return box
}
