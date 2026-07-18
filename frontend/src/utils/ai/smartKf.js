// ═══════════════════════════════════════════════════════════
// SMART_KF.JS — Smart Add Keyframe Logic
// Ported from DynamicMode dyn_smart_kf.js
// ═══════════════════════════════════════════════════════════

export function smartAddKeyframe(keyframes, time, box) {
  const t = parseFloat(time.toFixed(3))
  const newBox = {
    x: Math.round(box.x), y: Math.round(box.y),
    w: Math.round(box.w), h: Math.round(box.h)
  }
  let kfList = [...keyframes]

  // Find previous manual keyframe (anchor)
  let prevManualKf = null
  for (let i = kfList.length - 1; i >= 0; i--) {
    if (kfList[i].time < t - 0.05 && kfList[i].source === 'manual') {
      prevManualKf = kfList[i]
      break
    }
  }

  // Remove AI keyframes between anchor and current time
  let removedCount = 0
  if (prevManualKf) {
    const startT = prevManualKf.time
    const beforeLen = kfList.length
    kfList = kfList.filter(kf => {
      if (kf.source === 'manual') return true
      if (kf.time <= startT + 0.05) return true
      if (kf.time >= t - 0.05) return true
      return false
    })
    removedCount = beforeLen - kfList.length
  }

  // Add new manual keyframe
  const existing = kfList.find(kf => Math.abs(kf.time - t) < 0.05)
  if (existing) {
    existing.box = newBox
    existing.source = 'manual'
    existing.confidence = 1.0
  } else {
    kfList.push({ time: t, box: newBox, type: 'hold', source: 'manual', confidence: 1.0 })
  }

  kfList.sort((a, b) => a.time - b.time)

  // Interpolate gap if AI KFs were removed
  if (prevManualKf && removedCount > 0) {
    kfList = interpolateGap(kfList, prevManualKf.time, t, prevManualKf.box, newBox)
  }

  return { keyframes: kfList, removedCount, isNew: !existing }
}

function interpolateGap(kfList, t1, t2, box1, box2) {
  const gap = t2 - t1
  if (gap < 0.5) return kfList

  const step = 1.0
  for (let t = t1 + step; t < t2 - 0.1; t += step) {
    const ratio = (t - t1) / gap
    const interpBox = {
      x: Math.round(box1.x + (box2.x - box1.x) * ratio),
      y: Math.round(box1.y + (box2.y - box1.y) * ratio),
      w: Math.round(box1.w + (box2.w - box1.w) * ratio),
      h: Math.round(box1.h + (box2.h - box1.h) * ratio)
    }
    const exists = kfList.some(kf => Math.abs(kf.time - t) < 0.3)
    if (!exists) {
      kfList.push({
        time: parseFloat(t.toFixed(3)),
        box: interpBox, type: 'hold',
        source: 'interpolated', confidence: 0.95
      })
    }
  }
  kfList.sort((a, b) => a.time - b.time)
  return kfList
}
