"""
═══════════════════════════════════════════════════════
Grade: HSL Specific — 8-color targeted grading (OKLab)
═══════════════════════════════════════════════════════
"""

import numpy as np


def apply_hsl_specific(oklab_frame, hsl_arr):
    """
    Apply targeted Hue, Saturation, and Luminance shifts based on 8 predefined color bands.

    Args:
        oklab_frame: np.array (H, W, 3) float32 — OKLab [L, a, b]
        hsl_arr: list of 8 dicts [{'h':0, 's':0, 'l':0}, ...] mapping to:
                 Red, Orange, Yellow, Green, Cyan, Blue, Purple, Magenta
    """
    # Check if any adjustments exist
    if not hsl_arr or not any(c.get('h', 0) != 0 or c.get('s', 0) != 0 or c.get('l', 0) != 0 for c in hsl_arr):
        return oklab_frame

    result = oklab_frame.copy()
    
    L = result[..., 0]
    a = result[..., 1]
    b = result[..., 2]

    chroma = np.sqrt(a**2 + b**2)
    mask = chroma >= 0.001

    if not np.any(mask):
        return result

    # Calculate angles in degrees (match GLSL logic: 0 to 360)
    angles = np.arctan2(b[mask], a[mask]) * 180.0 / np.pi
    angles = np.mod(angles, 360.0)

    # 8 target angles
    # Red: 0, Orange: 30, Yellow: 60, Green: 120, Cyan: 180, Blue: 240, Purple: 280, Magenta: 320
    target_angles = np.array([0.0, 30.0, 60.0, 120.0, 180.0, 240.0, 280.0, 320.0], dtype=np.float32)

    total_shift_h = np.zeros_like(angles)
    total_shift_s = np.zeros_like(angles)
    total_shift_l = np.zeros_like(angles)
    total_weight = np.zeros_like(angles)

    for i in range(8):
        h_shift = float(hsl_arr[i].get('h', 0))
        s_shift = float(hsl_arr[i].get('s', 0))
        l_shift = float(hsl_arr[i].get('l', 0))

        if h_shift == 0.0 and s_shift == 0.0 and l_shift == 0.0:
            continue

        target = target_angles[i]
        diff = np.abs(angles - target)
        diff = np.minimum(diff, 360.0 - diff)

        # Gaussian falloff matching GLSL: exp(-(diff*diff)/800.0)
        w = np.exp(-(diff**2) / 800.0)

        total_shift_h += h_shift * w
        total_shift_s += s_shift * w
        total_shift_l += l_shift * w
        total_weight += w

    active_pixels = total_weight > 0.0
    if not np.any(active_pixels):
        return result

    # Apply shifts to active pixels
    w_h = total_shift_h[active_pixels]
    w_s = total_shift_s[active_pixels]
    w_l = total_shift_l[active_pixels]

    a_active = a[mask][active_pixels]
    b_active = b[mask][active_pixels]
    l_active = L[mask][active_pixels]

    # 1. Hue Shift (Rotate a, b)
    angle_shift_rad = w_h * np.pi / 180.0
    cos_a = np.cos(angle_shift_rad)
    sin_a = np.sin(angle_shift_rad)
    
    a_new = a_active * cos_a - b_active * sin_a
    b_new = a_active * sin_a + b_active * cos_a

    # 2. Saturation Shift (Scale a, b)
    sat_factor = 1.0 + (w_s * 0.01)
    a_new *= sat_factor
    b_new *= sat_factor

    # 3. Luminance Shift (Add to L scaled by current lightness)
    l_new = l_active + (w_l * 0.002 * l_active)

    # Reconstruct arrays
    L_out = L.copy()
    a_out = a.copy()
    b_out = b.copy()

    # Create full mask for the pixels that got changed
    final_mask = np.zeros_like(mask)
    final_mask[mask] = active_pixels

    L_out[final_mask] = np.clip(l_new, 0.0, 1.0)
    a_out[final_mask] = a_new
    b_out[final_mask] = b_new

    result[..., 0] = L_out
    result[..., 1] = a_out
    result[..., 2] = b_out

    return result
