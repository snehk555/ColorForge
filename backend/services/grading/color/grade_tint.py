"""
═══════════════════════════════════════════════════════
Grade: Tint — Green/Magenta shift in OKLab space
═══════════════════════════════════════════════════════
Single function: apply_tint()
"""

import numpy as np


def apply_tint(oklab_frame, tint_val):
    """
    Adjust tint by shifting the a channel (green↔magenta axis).
    Positive = magenta, Negative = green.

    Args:
        oklab_frame: np.array (H, W, 3) float32 — OKLab [L, a, b]
        tint_val:    float — adjustment (-100 to +100, 0 = no change)

    Returns:
        np.array (H, W, 3) float32 — adjusted OKLab frame
    """
    if abs(tint_val) < 0.1:
        return oklab_frame

    result = oklab_frame.copy()

    # Scale: tint_val of 100 shifts a by ~0.05
    shift = tint_val / 100.0 * 0.05
    result[..., 1] += shift  # a channel (green↔magenta)
    return result
