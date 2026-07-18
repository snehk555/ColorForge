// ═══════════════════════════════════════════════════════════
// DRAW_OVERLAY.JS — Crop Box Overlay Drawing Engine
// Ported from DynamicMode dyn_draw.js
// ═══════════════════════════════════════════════════════════

const DYN_HD = 8 // handle draw size (px)

export function drawDynOverlay(ctx, canvas, cropBox, cropEnabled, keyframes, videoEl, videoRenderRect) {
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  if (!cropBox || !cropEnabled) return

  // Dim everything outside crop
  ctx.fillStyle = 'rgba(0,0,0,0.45)'
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  ctx.clearRect(cropBox.x, cropBox.y, cropBox.w, cropBox.h)

  // Border with glow
  ctx.save()
  ctx.strokeStyle = '#ffaa00'
  ctx.lineWidth = 2.5
  ctx.shadowColor = '#ffaa00'
  ctx.shadowBlur = 12
  ctx.strokeRect(cropBox.x, cropBox.y, cropBox.w, cropBox.h)
  ctx.restore()

  // Rule of thirds grid
  ctx.strokeStyle = 'rgba(255,255,255,0.10)'
  ctx.lineWidth = 1
  ctx.setLineDash([3, 3])
  for (let i = 1; i <= 2; i++) {
    const fx = cropBox.x + (cropBox.w * i) / 3
    const fy = cropBox.y + (cropBox.h * i) / 3
    ctx.beginPath(); ctx.moveTo(fx, cropBox.y); ctx.lineTo(fx, cropBox.y + cropBox.h); ctx.stroke()
    ctx.beginPath(); ctx.moveTo(cropBox.x, fy); ctx.lineTo(cropBox.x + cropBox.w, fy); ctx.stroke()
  }
  ctx.setLineDash([])

  // 4 corner handles
  const corners = [
    { x: cropBox.x, y: cropBox.y },
    { x: cropBox.x + cropBox.w, y: cropBox.y },
    { x: cropBox.x, y: cropBox.y + cropBox.h },
    { x: cropBox.x + cropBox.w, y: cropBox.y + cropBox.h }
  ]
  corners.forEach(c => {
    ctx.fillStyle = '#fff'
    ctx.shadowColor = '#ffaa00'; ctx.shadowBlur = 4
    ctx.fillRect(c.x - DYN_HD / 2, c.y - DYN_HD / 2, DYN_HD, DYN_HD)
    ctx.shadowBlur = 0
  })

  // HUD label
  ctx.save()
  ctx.font = 'bold 11px Inter, monospace'
  ctx.textAlign = 'left'
  const kfCount = keyframes ? keyframes.length : 0
  const timeStr = videoEl && videoEl.readyState >= 2 ? videoEl.currentTime.toFixed(1) + 's' : '--'
  const label = `♦ Dynamic [${kfCount} KF] @${timeStr}`
  const labelW = ctx.measureText(label).width + 12
  const lx = cropBox.x + 2, ly = cropBox.y - 4
  ctx.fillStyle = '#ffaa00'; ctx.globalAlpha = 0.9
  ctx.fillRect(lx, ly - 14, labelW, 16)
  ctx.globalAlpha = 1
  ctx.fillStyle = '#000'
  ctx.fillText(label, lx + 5, ly - 2)
  ctx.restore()

  // Pixel dims
  if (videoEl && videoEl.videoWidth && videoRenderRect) {
    const sx = videoEl.videoWidth / videoRenderRect.w
    const sy = videoEl.videoHeight / videoRenderRect.h
    ctx.font = '9px Inter, monospace'
    ctx.fillStyle = 'rgba(255,255,255,0.4)'
    ctx.textAlign = 'center'
    ctx.fillText(`${Math.round(cropBox.w * sx)}×${Math.round(cropBox.h * sy)}`,
      cropBox.x + cropBox.w / 2, cropBox.y + cropBox.h + 12)
  }
}

export function drawGhostBox(ctx, liveBox) {
  if (!liveBox || !liveBox.box) return
  const b = liveBox.box
  const conf = liveBox.confidence || 0
  const src = liveBox.source || 'predict'
  const state = liveBox.state || 'tracking'

  let color, lw, blur
  if (state === 'predict_only') { color = 'rgba(255,165,0,0.8)'; lw = 2; blur = 8 }
  else if (src === 'fallback') { color = 'rgba(255,215,0,0.7)'; lw = 2; blur = 10 }
  else if (src === 'predict') { color = 'rgba(255,100,100,0.7)'; lw = 1.5; blur = 6 }
  else if (src === 'ai') { color = 'rgba(0,229,255,0.9)'; lw = 2.5; blur = 12 }
  else { color = 'rgba(0,229,255,0.5)'; lw = 1.5; blur = 6 }

  ctx.save()
  ctx.strokeStyle = color; ctx.lineWidth = lw
  ctx.setLineDash([6, 4])
  ctx.shadowColor = color; ctx.shadowBlur = blur
  ctx.strokeRect(b.x, b.y, b.w, b.h)
  ctx.setLineDash([])

  ctx.font = 'bold 9px Inter, monospace'
  ctx.fillStyle = color
  const stateTag = state === 'predict_only' ? '⚠️ PREDICT' : (src === 'fallback' ? '📌 HOLD' : (src === 'predict' ? '🎯 PREDICT' : `👁 AI ${src.toUpperCase()}`))
  ctx.fillText(`${stateTag} (${Math.round(conf * 100)}%)`, b.x + 3, b.y - 3)
  ctx.restore()
}
