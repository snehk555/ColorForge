"""
═══════════════════════════════════════════════════════
Grade: Contrast — S-curve on lightness in OKLab space
═══════════════════════════════════════════════════════
Single function: apply_contrast()
"""

import numpy as np


def apply_contrast(oklab_frame, contrast_val):
    """
    Adjust contrast using an S-curve applied to L channel in OKLab.

    Args:
        oklab_frame:  np.array (H, W, 3) float32 — OKLab [L, a, b]
        contrast_val: float — adjustment (-100 to +100, 0 = no change)

    Returns:
        np.array (H, W, 3) float32 — adjusted OKLab frame
    """
    if abs(contrast_val) < 0.1:
        return oklab_frame

    result = oklab_frame.copy()
    L = result[..., 0]

    # Map contrast_val (-100..+100) to a factor
    # Positive: steeper S-curve. Negative: flatter.
    factor = (contrast_val + 100.0) / 100.0  # 0.0 to 2.0, 1.0 = neutral
    factor = max(0.01, factor)

    # S-curve: shift to midpoint, scale, shift back
    midpoint = 0.5
    L = (L - midpoint) * factor + midpoint
    result[..., 0] = np.clip(L, 0.0, 1.0)
    return result
