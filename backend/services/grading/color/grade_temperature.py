"""
═══════════════════════════════════════════════════════
Grade: Temperature — Warm/Cool shift in OKLab space
═══════════════════════════════════════════════════════
Single function: apply_temperature()
"""

import numpy as np


def apply_temperature(oklab_frame, temp_val):
    """
    Adjust color temperature by shifting the b channel (blue↔yellow axis).
    Positive = warmer (yellow), Negative = cooler (blue).

    Args:
        oklab_frame: np.array (H, W, 3) float32 — OKLab [L, a, b]
        temp_val:    float — adjustment (-100 to +100, 0 = no change)

    Returns:
        np.array (H, W, 3) float32 — adjusted OKLab frame
    """
    if abs(temp_val) < 0.1:
        return oklab_frame

    result = oklab_frame.copy()

    # Scale: temp_val of 100 shifts b by ~0.05 (subtle but visible)
    shift = temp_val / 100.0 * 0.05
    result[..., 2] += shift  # b channel (blue↔yellow)
    return result
