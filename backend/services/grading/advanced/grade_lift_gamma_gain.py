"""
═══════════════════════════════════════════════════════
Grade: Lift / Gamma / Gain — 3-Way Color Wheel Control
═══════════════════════════════════════════════════════
DaVinci Resolve signature tool. Pushes shadows, midtones,
or highlights into specific colors using OKLab a/b shifts.
"""

import numpy as np


def apply_lift(oklab_frame, shift_a=0.0, shift_b=0.0):
    """Push shadows (L < 0.35) toward a color. shift_a = green↔red, shift_b = blue↔yellow."""
    if abs(shift_a) < 0.001 and abs(shift_b) < 0.001:
        return oklab_frame
    result = oklab_frame.copy()
    L = result[..., 0]
    mask = np.clip((0.35 - L) / 0.35, 0.0, 1.0)
    result[..., 1] += shift_a * mask
    result[..., 2] += shift_b * mask
    return result


def apply_gamma(oklab_frame, shift_a=0.0, shift_b=0.0):
    """Push midtones (0.25–0.75) toward a color."""
    if abs(shift_a) < 0.001 and abs(shift_b) < 0.001:
        return oklab_frame
    result = oklab_frame.copy()
    L = result[..., 0]
    mask = 1.0 - 2.0 * np.abs(L - 0.5)
    mask = np.clip(mask, 0.0, 1.0)
    result[..., 1] += shift_a * mask
    result[..., 2] += shift_b * mask
    return result


def apply_gain(oklab_frame, shift_a=0.0, shift_b=0.0):
    """Push highlights (L > 0.65) toward a color."""
    if abs(shift_a) < 0.001 and abs(shift_b) < 0.001:
        return oklab_frame
    result = oklab_frame.copy()
    L = result[..., 0]
    mask = np.clip((L - 0.65) / 0.35, 0.0, 1.0)
    result[..., 1] += shift_a * mask
    result[..., 2] += shift_b * mask
    return result
