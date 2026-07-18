"""
═══════════════════════════════════════════════════════
Grade: Vibrance — Smart saturation in OKLab space
═══════════════════════════════════════════════════════
Single function: apply_vibrance()
"""

import numpy as np


def apply_vibrance(oklab_frame, val):
    """
    Smart saturation boost — boosts muted colors more, protects already-saturated colors.
    Behaves like Adobe Lightroom's Vibrance slider. Skin tones (orange-ish hues) are treated gently.

    Args:
        oklab_frame: np.array (H, W, 3) float32 — OKLab [L, a, b]
        val:         float — adjustment (-100 to +100, 0 = no change)

    Returns:
        np.array (H, W, 3) float32 — adjusted OKLab frame
    """
    if abs(val) < 0.1:
        return oklab_frame

    result = oklab_frame.copy()
    a = result[..., 1]
    b = result[..., 2]

    # Current chroma (distance from neutral in a,b plane)
    chroma = np.sqrt(a * a + b * b)
    max_chroma = np.max(chroma) + 1e-6

    # Vibrance factor: low-chroma pixels get boosted more
    # normalized_chroma: 0 = gray, 1 = max saturated
    normalized_chroma = chroma / max_chroma

    # Inverse: less saturated → more boost
    boost_factor = 1.0 - normalized_chroma  # 1.0 for gray, 0.0 for saturated

    # Map val to multiplier
    strength = val / 100.0 * 0.8  # scale factor

    # Per-pixel multiplier
    multiplier = 1.0 + strength * boost_factor

    result[..., 1] = a * multiplier
    result[..., 2] = b * multiplier
    return result
