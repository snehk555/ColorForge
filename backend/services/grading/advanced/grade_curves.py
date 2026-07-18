"""
═══════════════════════════════════════════════════════
Grade: Custom Curves — Spline-based LUT in OKLab
═══════════════════════════════════════════════════════
"""

import numpy as np


from scipy.interpolate import PchipInterpolator

def _build_lut_from_points(points, size=256):
    """Build a 256-entry LUT from control points using PCHIP interpolation."""
    if not points or len(points) < 2:
        return np.arange(size, dtype=np.float32) / (size - 1)
        
    sorted_pts = sorted(points, key=lambda p: p[0])
    xs = np.array([p[0] for p in sorted_pts], dtype=np.float32)
    ys = np.array([p[1] for p in sorted_pts], dtype=np.float32)
    
    # Ensure strict monotonicity for PCHIP
    _, unique_indices = np.unique(xs, return_index=True)
    xs = xs[unique_indices]
    ys = ys[unique_indices]
    
    if len(xs) < 2:
        return np.full(size, ys[0] if len(ys) > 0 else 0.0, dtype=np.float32)
        
    interpolator = PchipInterpolator(xs, ys, extrapolate=True)
    x_indices = np.linspace(0.0, 1.0, size)
    lut = interpolator(x_indices)
    
    return np.clip(lut, 0.0, 1.0).astype(np.float32)


def apply_curves(oklab_frame, curve_points):
    """
    Apply custom curve to L (lightness) channel in OKLab.
    curve_points: list of [x, y] normalized (0–1), e.g. [[0,0],[0.25,0.2],[0.75,0.8],[1,1]]
    """
    if not curve_points or len(curve_points) < 2:
        return oklab_frame
    result = oklab_frame.copy()
    lut = _build_lut_from_points(curve_points)
    L = result[..., 0]
    indices = np.clip(L * 255, 0, 255).astype(np.int32)
    result[..., 0] = lut[indices]
    return result


def apply_rgb_curves(rgb_frame, r_points=None, g_points=None, b_points=None):
    """
    Apply per-channel RGB curves. Operates on sRGB uint8 frame.
    Each channel: list of [x, y] normalized (0–1).
    """
    if not r_points and not g_points and not b_points:
        return rgb_frame
    result = rgb_frame.copy().astype(np.float32) / 255.0
    for ch, points in enumerate([r_points, g_points, b_points]):
        if points and len(points) >= 2:
            lut = _build_lut_from_points(points)
            indices = np.clip(result[..., ch] * 255, 0, 255).astype(np.int32)
            result[..., ch] = lut[indices]
    return np.clip(result * 255, 0, 255).astype(np.uint8)
