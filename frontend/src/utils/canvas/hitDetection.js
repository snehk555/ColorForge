// ═══════════════════════════════════════════════════════════
// HIT_DETECTION.JS — Handle & Box Hit Testing
// Ported from DynamicMode dyn_hit_detection.js
// ═══════════════════════════════════════════════════════════

const DYN_HS = 14 // handle hit size (px)

export function hitHandle(mx, my, cropBox) {
  if (!cropBox) return null
  const b = cropBox
  const corners = [
    { n: 'tl', x: b.x, y: b.y }, { n: 'tr', x: b.x + b.w, y: b.y },
    { n: 'bl', x: b.x, y: b.y + b.h }, { n: 'br', x: b.x + b.w, y: b.y + b.h }
  ]
  for (const c of corners) {
    if (Math.abs(mx - c.x) <= DYN_HS && Math.abs(my - c.y) <= DYN_HS) return c.n
  }
  return null
}

export function hitBox(mx, my, cropBox) {
  return cropBox && mx >= cropBox.x && mx <= cropBox.x + cropBox.w &&
    my >= cropBox.y && my <= cropBox.y + cropBox.h
}
