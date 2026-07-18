"""
═══════════════════════════════════════════════════════
Grade: Hue Shift — Rotate hue in OKLab color plane
═══════════════════════════════════════════════════════
Single function: apply_hue_shift()
"""

import numpy as np


def apply_hue_shift(oklab_frame, degrees):
    """
    Rotate hue by rotating the (a, b) plane by the given angle.
    Similar to DaVinci Resolve's Hue vs Hue wheel.

    Args:
        oklab_frame: np.array (H, W, 3) float32 — OKLab [L, a, b]
        degrees:     float — rotation angle in degrees (-180 to +180, 0 = no change)

    Returns:
        np.array (H, W, 3) float32 — adjusted OKLab frame
    """
    if abs(degrees) < 0.1:
        return oklab_frame

    result = oklab_frame.copy()
    a = result[..., 1]
    b = result[..., 2]

    # Convert degrees to radians
    rad = np.radians(degrees)
    cos_r = np.cos(rad)
    sin_r = np.sin(rad)

    # 2D rotation of (a, b) plane
    new_a = a * cos_r - b * sin_r
    new_b = a * sin_r + b * cos_r

    result[..., 1] = new_a
    result[..., 2] = new_b
    return result
