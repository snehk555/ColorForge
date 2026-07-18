"""
═══════════════════════════════════════════════════════
Grade: Exposure — Adjust lightness in OKLab space
═══════════════════════════════════════════════════════
Single function: apply_exposure()
"""

import numpy as np


def apply_exposure(oklab_frame, exposure_val):
    """
    Adjust exposure (overall brightness) by shifting the L (lightness) channel.

    Args:
        oklab_frame:  np.array (H, W, 3) float32 — OKLab [L, a, b]
        exposure_val: float — adjustment value (-2.0 to +2.0, 0 = no change)

    Returns:
        np.array (H, W, 3) float32 — adjusted OKLab frame
    """
    if abs(exposure_val) < 0.001:
        return oklab_frame

    result = oklab_frame.copy()
    # Scale factor: exposure_val of 1.0 ≈ +1 stop (doubles lightness)
    factor = np.power(2.0, exposure_val)
    result[..., 0] = np.clip(result[..., 0] * factor, 0.0, 1.0)
    return result
