// ═══════════════════════════════════════════════════════════
// DYN_UTILS.JS — Common Utility Functions
// Ported from DynamicMode dyn_utils.js
// ═══════════════════════════════════════════════════════════

export function formatTime(sec) {
  if (!sec || isNaN(sec)) return '0:00'
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

export function formatTimePrecise(sec, decimals = 3) {
  const value = Number(sec)
  if (!Number.isFinite(value)) return '0:00'

  const safeDecimals = Math.max(0, Math.min(3, Number(decimals) || 0))
  const sign = value < 0 ? '-' : ''
  const abs = Math.abs(value)
  const hours = Math.floor(abs / 3600)
  const minutes = Math.floor(abs / 60)
  const minutePart = hours > 0 ? minutes % 60 : minutes
  const seconds = abs % 60

  let secondsText = seconds.toFixed(safeDecimals)
  if (safeDecimals > 0) {
    secondsText = secondsText
      .replace(/(\.\d*?[1-9])0+$/, '$1')
      .replace(/\.0+$/, '')
  }

  const [wholeSeconds, fraction = ''] = secondsText.split('.')
  const secondPart = wholeSeconds.padStart(2, '0')
  const preciseSeconds = fraction ? `${secondPart}.${fraction}` : secondPart

  if (hours > 0) {
    return `${sign}${hours}:${String(minutePart).padStart(2, '0')}:${preciseSeconds}`
  }
  return `${sign}${minutePart}:${preciseSeconds}`
}

export function clamp(val, min, max) {
  return Math.max(min, Math.min(max, val))
}

export function deepClone(obj) {
  return JSON.parse(JSON.stringify(obj))
}
