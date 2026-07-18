// ═══════════════════════════════════════════════════════════
// apiConfig.js — Dynamic API Base URL
// Auto-detects local vs Colab/tunnel environment
// ═══════════════════════════════════════════════════════════

function normalizeBase(base) {
  return base.replace(/\/+$/, '')
}

function getApiBase() {
  if (typeof window === 'undefined') {
    return 'http://127.0.0.1:5050'
  }

  const envBase = (import.meta.env.VITE_API_BASE || '').trim()
  if (envBase) {
    return normalizeBase(envBase)
  }

  const { hostname } = window.location
  // Local development: both Vite dev server and Flask on same machine
  if (hostname === 'localhost' || hostname === '127.0.0.1') {
    return 'http://127.0.0.1:5050'
  }
  // Production build served by Flask / tunnel-hosted app: same-origin API
  return ''
}

export const API_BASE = getApiBase()

export function apiUrl(path) {
  const safePath = path.startsWith('/') ? path : `/${path}`
  return `${API_BASE}${safePath}`
}
