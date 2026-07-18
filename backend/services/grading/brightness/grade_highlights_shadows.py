"""
═══════════════════════════════════════════════════════
Grade: Highlights & Shadows — Selective lightness control
═══════════════════════════════════════════════════════
Two functions:
  - apply_highlights()
  - apply_shadows()
"""

import numpy as np


def apply_highlights(oklab_frame, val):
    """
    Adjust highlights — only affects bright pixels (L > threshold).

    Args:
        oklab_frame: np.array (H, W, 3) float32 — OKLab [L, a, b]
        val:         float — adjustment (-100 to +100, 0 = no change)

    Returns:
        np.array (H, W, 3) float32 — adjusted OKLab frame
    """
    if abs(val) < 0.1:
        return oklab_frame

    result = oklab_frame.copy()
    L = result[..., 0]

    threshold = 0.55
    # Create soft mask: 0 below threshold, ramps to 1 above
    highlight_mask = np.clip((L - threshold) / (1.0 - threshold + 1e-6), 0.0, 1.0)

    # Apply adjustment only to highlighted areas
    shift = val / 100.0 * 0.3  # max shift ±0.3 in L
    L = L + shift * highlight_mask
    result[..., 0] = np.clip(L, 0.0, 1.0)
    return result


def apply_shadows(oklab_frame, val):
    """
    Adjust shadows — only affects dark pixels (L < threshold).

    Args:
        oklab_frame: np.array (H, W, 3) float32 — OKLab [L, a, b]
        val:         float — adjustment (-100 to +100, 0 = no change)

    Returns:
        np.array (H, W, 3) float32 — adjusted OKLab frame
    """
    if abs(val) < 0.1:
        return oklab_frame

    result = oklab_frame.copy()
    L = result[..., 0]

    threshold = 0.45
    # Create soft mask: 1 below threshold, ramps to 0 above
    shadow_mask = np.clip((threshold - L) / (threshold + 1e-6), 0.0, 1.0)

    # Apply adjustment only to shadow areas
    shift = val / 100.0 * 0.3  # max shift ±0.3 in L
    L = L + shift * shadow_mask
    result[..., 0] = np.clip(L, 0.0, 1.0)
    return result
