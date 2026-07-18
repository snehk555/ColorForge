// ═══════════════════════════════════════════════════════════
// CROP_BOX.JS — Default Box Creation & Clamping
// Ported from DynamicMode dyn_box.js
// ═══════════════════════════════════════════════════════════

const DYN_MB = 40 // minimum box dimension (px)

export function createDefaultBox(canvasW, canvasH, aspect) {
  let bh = canvasH * 0.75
  let bw = bh * aspect
  if (bw > canvasW * 0.95) {
    bw = canvasW * 0.95
    bh = bw / aspect
  }
  const box = { x: (canvasW - bw) / 2, y: (canvasH - bh) / 2, w: bw, h: bh }
  return clampBox(box, canvasW, canvasH, aspect)
}

export function clampBox(box, canvasW, canvasH, aspect) {
  if (!box) return box
  const b = { ...box }
  if (canvasW <= 0 || canvasH <= 0) return b

  if (b.w < DYN_MB) { b.w = DYN_MB; b.h = DYN_MB / aspect }
  if (b.h < DYN_MB) { b.h = DYN_MB; b.w = DYN_MB * aspect }
  if (b.w > canvasW) { b.w = canvasW; b.h = b.w / aspect }
  if (b.h > canvasH) { b.h = canvasH; b.w = b.h * aspect }
  if (b.w > canvasW) { b.w = canvasW; b.h = b.w / aspect }

  if (b.x < 0) b.x = 0
  if (b.y < 0) b.y = 0
  if (b.x + b.w > canvasW) b.x = canvasW - b.w
  if (b.y + b.h > canvasH) b.y = canvasH - b.h
  if (b.x < 0) b.x = 0
  if (b.y < 0) b.y = 0

  return b
}

export const MIN_BOX_DIM = DYN_MB
