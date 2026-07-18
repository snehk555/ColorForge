// ═══════════════════════════════════════════════════════════
// EASING.JS — V5 Easing Functions (33 easing curves)
// Ported from DynamicMode dyn_easing.js
// ═══════════════════════════════════════════════════════════

export const V5_EASINGS = {
  linear: t => t,
  ease_in_quad: t => t * t,
  ease_out_quad: t => t * (2 - t),
  ease_in_out_quad: t => t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2,
  ease_in_cubic: t => t * t * t,
  ease_out_cubic: t => 1 - Math.pow(1 - t, 3),
  ease_in_out_cubic: t => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2,
  ease_in_quart: t => t * t * t * t,
  ease_out_quart: t => 1 - Math.pow(1 - t, 4),
  ease_in_out_quart: t => t < 0.5 ? 8 * t * t * t * t : 1 - Math.pow(-2 * t + 2, 4) / 2,
  ease_in_quint: t => t * t * t * t * t,
  ease_out_quint: t => 1 - Math.pow(1 - t, 5),
  ease_in_out_quint: t => t < 0.5 ? 16 * t * t * t * t * t : 1 - Math.pow(-2 * t + 2, 5) / 2,
  ease_in_sine: t => 1 - Math.cos((t * Math.PI) / 2),
  ease_out_sine: t => Math.sin((t * Math.PI) / 2),
  ease_in_out_sine: t => -(Math.cos(Math.PI * t) - 1) / 2,
  ease_in_expo: t => t === 0 ? 0 : Math.pow(2, 10 * t - 10),
  ease_out_expo: t => t === 1 ? 1 : 1 - Math.pow(2, -10 * t),
  ease_in_out_expo: t => t === 0 ? 0 : t === 1 ? 1 : t < 0.5 ? Math.pow(2, 20 * t - 10) / 2 : (2 - Math.pow(2, -20 * t + 10)) / 2,
  ease_in_circ: t => 1 - Math.sqrt(1 - t * t),
  ease_out_circ: t => Math.sqrt(1 - Math.pow(t - 1, 2)),
  ease_in_out_circ: t => t < 0.5 ? (1 - Math.sqrt(1 - Math.pow(2 * t, 2))) / 2 : (Math.sqrt(1 - Math.pow(-2 * t + 2, 2)) + 1) / 2,
  ease_in_elastic: t => { if (t === 0 || t === 1) return t; return -Math.pow(2, 10 * t - 10) * Math.sin((t * 10 - 10.75) * ((2 * Math.PI) / 3)); },
  ease_out_elastic: t => { if (t === 0 || t === 1) return t; return Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * ((2 * Math.PI) / 3)) + 1; },
  ease_in_out_elastic: t => { if (t === 0 || t === 1) return t; return t < 0.5 ? -(Math.pow(2, 20 * t - 10) * Math.sin((20 * t - 11.125) * ((2 * Math.PI) / 4.5))) / 2 : (Math.pow(2, -20 * t + 10) * Math.sin((20 * t - 11.125) * ((2 * Math.PI) / 4.5))) / 2 + 1; },
  ease_in_back: t => { const s = 1.70158; return t * t * ((s + 1) * t - s); },
  ease_out_back: t => { const s = 1.70158; return 1 + (--t) * t * ((s + 1) * t + s); },
  ease_in_out_back: t => { const s = 1.70158 * 1.525; return t < 0.5 ? (Math.pow(2 * t, 2) * ((s + 1) * 2 * t - s)) / 2 : (Math.pow(2 * t - 2, 2) * ((s + 1) * (t * 2 - 2) + s) + 2) / 2; },
  ease_out_bounce: t => { const n1 = 7.5625, d1 = 2.75; if (t < 1 / d1) return n1 * t * t; if (t < 2 / d1) return n1 * (t -= 1.5 / d1) * t + 0.75; if (t < 2.5 / d1) return n1 * (t -= 2.25 / d1) * t + 0.9375; return n1 * (t -= 2.625 / d1) * t + 0.984375; },
  ease_in_bounce: t => 1 - V5_EASINGS.ease_out_bounce(1 - t),
  ease_in_out_bounce: t => t < 0.5 ? (1 - V5_EASINGS.ease_out_bounce(1 - 2 * t)) / 2 : (1 + V5_EASINGS.ease_out_bounce(2 * t - 1)) / 2,
}

export function getEasingFn(name) {
  return V5_EASINGS[name] || V5_EASINGS.ease_out_cubic
}
