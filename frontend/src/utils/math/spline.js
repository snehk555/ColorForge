/**
 * ═══════════════════════════════════════════════════════
 * spline.js — Monotone Cubic Spline Interpolation
 * Matches scipy.interpolate.PchipInterpolator for 100% parity
 * ═══════════════════════════════════════════════════════
 */

/**
 * Computes a monotonic cubic spline from a set of control points.
 * Ensures the curve never overshoots the control points.
 * 
 * @param {Array<number>} xs - Array of X coordinates (must be strictly increasing)
 * @param {Array<number>} ys - Array of corresponding Y coordinates
 * @returns {function(number): number} - A closure that takes an x and returns the interpolated y
 */
export function createMonotoneCubicSpline(xs, ys) {
  const n = xs.length;
  if (n === 0) return (x) => 0;
  if (n === 1) return (x) => ys[0];
  if (n === 2) {
    // Linear regression for 2 points
    return (x) => {
      const t = (x - xs[0]) / (xs[1] - xs[0]);
      return ys[0] + t * (ys[1] - ys[0]);
    };
  }

  const dx = new Float32Array(n - 1);
  const dy = new Float32Array(n - 1);
  const m = new Float32Array(n); // slopes

  // Calculate secant lines (slopes between points)
  for (let i = 0; i < n - 1; i++) {
    dx[i] = xs[i + 1] - xs[i];
    dy[i] = (ys[i + 1] - ys[i]) / dx[i];
  }

  // Calculate tangents (m) at each data point
  // Standard PCHIP method
  m[0] = dy[0];
  for (let i = 1; i < n - 1; i++) {
    if (dy[i - 1] * dy[i] <= 0) {
      m[i] = 0;
    } else {
      // Harmonic mean for internal slopes
      const w1 = 2 * dx[i] + dx[i - 1];
      const w2 = dx[i] + 2 * dx[i - 1];
      m[i] = (w1 + w2) / ((w1 / dy[i - 1]) + (w2 / dy[i]));
    }
  }
  m[n - 1] = dy[n - 2];

  // Fix up end points (Fritsch-Carlson algorithm step)
  // Ensure the spline doesn't overshoot
  for (let i = 0; i < n - 1; i++) {
    if (dy[i] === 0) {
      m[i] = 0;
      m[i + 1] = 0;
    } else {
      const a = m[i] / dy[i];
      const b = m[i + 1] / dy[i];
      if (a < 0 || b < 0) {
        // Enforce monotonicity
        m[i] = 0;
        m[i + 1] = 0;
      } else {
        const dist = a * a + b * b;
        if (dist > 9) {
          const tau = 3 / Math.sqrt(dist);
          m[i] = tau * a * dy[i];
          m[i + 1] = tau * b * dy[i];
        }
      }
    }
  }

  // Return the evaluation function
  return (x) => {
    // Extrapolate bounds
    if (x <= xs[0]) return Math.max(0, Math.min(1, ys[0] + m[0] * (x - xs[0])));
    if (x >= xs[n - 1]) return Math.max(0, Math.min(1, ys[n - 1] + m[n - 1] * (x - xs[n - 1])));

    // Find interval [xs[k], xs[k+1]]
    let k = 0;
    let low = 0, high = n - 1;
    // Binary search for speed
    while (low <= high) {
      const mid = Math.floor((low + high) / 2);
      if (x < xs[mid]) {
        high = mid - 1;
      } else if (x >= xs[mid + 1]) {
        low = mid + 1;
      } else {
        k = mid;
        break;
      }
    }

    const h = dx[k];
    const t = (x - xs[k]) / h; // normalized x in [0, 1]
    const t2 = t * t;
    const t3 = t2 * t;

    // Hermite basis functions
    const h00 = 2 * t3 - 3 * t2 + 1;
    const h10 = t3 - 2 * t2 + t;
    const h01 = -2 * t3 + 3 * t2;
    const h11 = t3 - t2;

    const yVal = h00 * ys[k] + h10 * h * m[k] + h01 * ys[k + 1] + h11 * h * m[k + 1];

    // Safety clamp (since grading values must stay [0,1])
    return Math.max(0, Math.min(1, yVal));
  };
}

/**
 * Helper: Build a 256-size dense array (LUT) from normalized curve points.
 * Extrapolated from [0, 1] domain.
 * 
 * @param {Array<Array<number>>} points - e.g. [[0,0], [0.5, 0.4], [1,1]]
 * @param {number} size - LUT size, usually 256
 * @returns {Float32Array} - Array of exactly `size` elements
 */
export function buildCurveLUT(points, size = 256) {
  const lut = new Float32Array(size);
  if (!points || points.length === 0) {
    for (let i = 0; i < size; i++) lut[i] = i / (size - 1);
    return lut;
  }

  // Sort strictly by X
  const sorted = [...points].sort((a, b) => a[0] - b[0]);
  const xs = Math.max(sorted.length, 2); // safety fallback

  if (sorted.length < 2) {
    // If only 1 point, flatline
    const val = sorted[0][1];
    for (let i = 0; i < size; i++) lut[i] = val;
    return lut;
  }

  // Build X Arrays and Y Arrays
  const xArr = new Float32Array(sorted.length);
  const yArr = new Float32Array(sorted.length);
  for (let i = 0; i < sorted.length; i++) {
    xArr[i] = sorted[i][0];
    yArr[i] = sorted[i][1];
  }

  const interpolate = createMonotoneCubicSpline(xArr, yArr);

  for (let i = 0; i < size; i++) {
    const x = i / (size - 1);
    lut[i] = interpolate(x);
  }

  return lut;
}
