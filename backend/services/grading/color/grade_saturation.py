"""
═══════════════════════════════════════════════════════
Grade: Saturation — Scale chroma in OKLab space
═══════════════════════════════════════════════════════
Single function: apply_saturation()
"""

import numpy as np


def apply_saturation(oklab_frame, sat_val):
    """
    Adjust color saturation by scaling a and b channels (chroma) in OKLab.

    Args:
        oklab_frame: np.array (H, W, 3) float32 — OKLab [L, a, b]
        sat_val:     float — adjustment (-100 to +100, 0 = no change)

    Returns:
        np.array (H, W, 3) float32 — adjusted OKLab frame
    """
    if abs(sat_val) < 0.1:
        return oklab_frame

    result = oklab_frame.copy()

    # Map sat_val (-100..+100) to multiplier (0.0..2.0, 1.0 = neutral)
    factor = (sat_val + 100.0) / 100.0
    factor = max(0.0, factor)

    result[..., 1] *= factor  # a channel
    result[..., 2] *= factor  # b channel
    return result
