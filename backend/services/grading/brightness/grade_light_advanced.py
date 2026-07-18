"""
═══════════════════════════════════════════════════════
Grade: Light Advanced — Brightness, Whites, Blacks (OKLab)
═══════════════════════════════════════════════════════
"""

import numpy as np


def apply_brightness(oklab_frame, amount):
    """
    Linear brightness shift on the L channel.
    Amount (-100 to 100) -> linear shift
    """
    if abs(amount) < 0.001:
        return oklab_frame

    result = oklab_frame.copy()
    result[..., 0] = np.clip(result[..., 0] + (amount * 0.005), 0.0, 1.0)
    return result


def apply_whites(oklab_frame, amount):
    """
    Hard emphasis on whites (L > 0.7).
    """
    if abs(amount) < 0.001:
        return oklab_frame

    result = oklab_frame.copy()
    L = result[..., 0]
    
    # smoothstep(0.7, 1.0, L)
    t = np.clip((L - 0.7) / (1.0 - 0.7), 0.0, 1.0)
    w = t * t * (3.0 - 2.0 * t)
    
    result[..., 0] = np.clip(L + w * (amount * 0.005), 0.0, 1.0)
    return result


def apply_blacks(oklab_frame, amount):
    """
    Hard emphasis on blacks (L < 0.3).
    """
    if abs(amount) < 0.001:
        return oklab_frame

    result = oklab_frame.copy()
    L = result[..., 0]
    
    # 1.0 - smoothstep(0.0, 0.3, L)
    t = np.clip((L - 0.0) / (0.3 - 0.0), 0.0, 1.0)
    w = 1.0 - (t * t * (3.0 - 2.0 * t))
    
    result[..., 0] = np.clip(L + w * (amount * 0.005), 0.0, 1.0)
    return result
