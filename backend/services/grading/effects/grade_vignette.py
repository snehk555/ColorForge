"""
═══════════════════════════════════════════════════════
Grade: Vignette — Edge darkening in OKLab L channel
═══════════════════════════════════════════════════════
"""

import numpy as np


def apply_vignette(oklab_frame, amount=0, size=100, roundness=0, feather=50, expos=0, high=0):
    """
    Apply advanced vignette effect matching GLSL math.
    amount: -100 to 100 (negative = white vignette, positive = black vignette)
    size: 0 to 100
    roundness: -100 to 100 (adjusts aspect ratio)
    feather: 0 to 100
    expos: -100 to 100
    high: 0 to 100
    """
    if amount == 0 and expos == 0 and high == 0:
        return oklab_frame

    result = oklab_frame.copy()
    L = result[..., 0]
    
    h, w = result.shape[:2]
    aspect = float(w) / float(h)
    
    # Map roundness (-100 to 100) to aspect ratio multiplier
    aspect_mult = 1.0 + (roundness * 0.01) * (1.0 - aspect)
    
    Y, X = np.ogrid[:h, :w]
    # Normalize coordinates to -0.5 to 0.5
    cx = (X / w) - 0.5
    cy = (Y / h) - 0.5
    
    # Apply aspect and roundness to x coordinate
    cx = cx * aspect * aspect_mult
    
    dist = np.sqrt(cx**2 + cy**2)
    
    # Map size (0 to 100) and feather (0 to 100)
    base_radius = 0.5 * (1.1 - size * 0.01)
    feather_blur = 0.1 + (feather * 0.005)
    
    # Smoothstep: smoothstep(edge0, edge1, x)
    edge0 = base_radius - feather_blur
    edge1 = base_radius + feather_blur
    
    # Handle division by zero if feather is extremely small
    if edge1 == edge0:
        vig = np.where(dist < edge0, 0.0, 1.0)
    else:
        t = np.clip((dist - edge0) / (edge1 - edge0), 0.0, 1.0)
        vig = t * t * (3.0 - 2.0 * t)
        
    if amount != 0:
        # mix(1.0, 1.0 - (amount * 0.01), vig)
        L *= (1.0 - (amount * 0.01) * vig)
        
    if expos != 0:
        # mix(1.0, pow(2.0, (expos * 0.01) * -0.5), vig)
        L *= (1.0 + (np.power(2.0, (expos * 0.01) * -0.5) - 1.0) * vig)
        
    if high != 0:
        # w = smoothstep(0.5, 1.0, L)
        w_t = np.clip((L - 0.5) / 0.5, 0.0, 1.0)
        w_high = w_t * w_t * (3.0 - 2.0 * w_t)
        # L += w * ((high - 50.0) * -0.01) * vig
        L += w_high * ((high - 50.0) * -0.01) * vig
        
    result[..., 0] = np.clip(L, 0.0, 1.0)
    return result
