"""
═══════════════════════════════════════════════════════
Grade: Color Boost — Smart saturation with skin protection
═══════════════════════════════════════════════════════
DaVinci's Color Boost: boosts muted colors, protects skin tones.
"""

import numpy as np


def apply_color_boost(oklab_frame, amount=0):
    """
    Boost muted colors more, protect skin tones (warm hues near a>0, b>0).
    amount: -100 to +100
    """
    if abs(amount) < 0.5:
        return oklab_frame
    result = oklab_frame.copy()
    a = result[..., 1]
    b = result[..., 2]
    chroma = np.sqrt(a * a + b * b)
    max_chroma = np.max(chroma) + 1e-6
    normalized = chroma / max_chroma
    boost = 1.0 - normalized  # muted = more boost
    # Skin protection: reduce boost where a > 0 and b > 0 and hue ~30-50° (skin zone)
    hue_angle = np.arctan2(b, a) * 180 / np.pi
    skin_mask = ((hue_angle > 15) & (hue_angle < 60) & (a > 0.01)).astype(np.float32)
    boost *= (1.0 - 0.7 * skin_mask)  # 70% less boost on skin
    strength = amount / 100.0 * 0.8
    multiplier = 1.0 + strength * boost
    result[..., 1] = a * multiplier
    result[..., 2] = b * multiplier
    return result
