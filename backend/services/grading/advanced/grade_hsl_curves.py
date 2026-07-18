"""
═══════════════════════════════════════════════════════
Grade: HSL Curves — Hue vs Sat, Hue vs Lum in OKLab
═══════════════════════════════════════════════════════
DaVinci HSL Qualifier/Curves style control
"""

import numpy as np


def _get_hue_degrees(a, b):
    """Get hue angle in degrees (0–360) from OKLab a,b channels."""
    return (np.arctan2(b, a) * 180 / np.pi) % 360


def apply_hue_vs_sat(oklab_frame, curve_points):
    """
    Adjust saturation per hue range.
    curve_points: list of [hue_deg, sat_multiplier], e.g. [[0, 1.0], [120, 0.5], [240, 1.5], [360, 1.0]]
    """
    if not curve_points or len(curve_points) < 2:
        return oklab_frame
    result = oklab_frame.copy()
    a, b = result[..., 1], result[..., 2]
    hue = _get_hue_degrees(a, b)
    xs = [p[0] for p in sorted(curve_points, key=lambda p: p[0])]
    ys = [p[1] for p in sorted(curve_points, key=lambda p: p[0])]
    multiplier = np.interp(hue.flatten(), xs, ys).reshape(hue.shape).astype(np.float32)
    result[..., 1] *= multiplier
    result[..., 2] *= multiplier
    return result


def apply_hue_vs_lum(oklab_frame, curve_points):
    """
    Adjust luminance per hue range.
    curve_points: list of [hue_deg, lum_offset], e.g. [[0, 0], [120, 0.1], [240, -0.1], [360, 0]]
    """
    if not curve_points or len(curve_points) < 2:
        return oklab_frame
    result = oklab_frame.copy()
    a, b = result[..., 1], result[..., 2]
    hue = _get_hue_degrees(a, b)
    xs = [p[0] for p in sorted(curve_points, key=lambda p: p[0])]
    ys = [p[1] for p in sorted(curve_points, key=lambda p: p[0])]
    offset = np.interp(hue.flatten(), xs, ys).reshape(hue.shape).astype(np.float32)
    result[..., 0] = np.clip(result[..., 0] + offset, 0.0, 1.0)
    return result
