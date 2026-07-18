"""
═══════════════════════════════════════════════════════
Grade Pipeline — Master orchestrator for layered grading
═══════════════════════════════════════════════════════
"""

import numpy as np
from .oklab_convert import srgb_to_oklab, oklab_to_srgb
from ..brightness.grade_exposure import apply_exposure
from ..brightness.grade_light_advanced import apply_brightness, apply_whites, apply_blacks
from ..brightness.grade_contrast import apply_contrast
from ..color.grade_saturation import apply_saturation
from ..color.grade_temperature import apply_temperature
from ..color.grade_tint import apply_tint
from ..brightness.grade_highlights_shadows import apply_highlights, apply_shadows
from ..color.grade_hue_shift import apply_hue_shift
from ..color.grade_vibrance import apply_vibrance
from ..advanced.grade_hsl_specific import apply_hsl_specific
from ..effects.grade_sharpen import apply_sharpen
from ..advanced.grade_lift_gamma_gain import apply_lift, apply_gamma, apply_gain
from ..effects.grade_vignette import apply_vignette
from ..color.grade_color_boost import apply_color_boost
from ..advanced.grade_curves import apply_curves
from ..effects.grade_midtone_detail import apply_midtone_detail


def _apply_params_to_oklab(oklab_frame, params):
    """Apply a set of grading parameters to an OKLab frame."""
    if not params:
        return oklab_frame
    result = oklab_frame

    # Primary corrections (Light Group)
    if params.get('group_light_enabled', True):
        if params.get('exposure', 0):
            result = apply_exposure(result, params['exposure'])
        if params.get('brightness', 0):
            result = apply_brightness(result, params['brightness'])
        if params.get('contrast', 0):
            result = apply_contrast(result, params['contrast'])
        if params.get('highlights', 0):
            result = apply_highlights(result, params['highlights'])
        if params.get('shadows', 0):
            result = apply_shadows(result, params['shadows'])
        if params.get('whites', 0):
            result = apply_whites(result, params['whites'])
        if params.get('blacks', 0):
            result = apply_blacks(result, params['blacks'])

    # White balance & Color (Color Group)
    if params.get('group_color_enabled', True):
        if params.get('temperature', 0):
            result = apply_temperature(result, params['temperature'])
        if params.get('tint', 0):
            result = apply_tint(result, params['tint'])
        if params.get('saturation', 0):
            result = apply_saturation(result, params['saturation'])
        if params.get('vibrance', 0):
            result = apply_vibrance(result, params['vibrance'])
        if params.get('color_boost', 0):
            result = apply_color_boost(result, params['color_boost'])
        if params.get('hue_shift', 0):
            result = apply_hue_shift(result, params['hue_shift'])
            
        # HSL Specific
        hsl_arr = []
        colors = ['red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'purple', 'magenta']
        for c in colors:
            hsl_arr.append({
                'h': params.get(f'hsl_{c}_num_h', 0),
                's': params.get(f'hsl_{c}_num_s', 0),
                'l': params.get(f'hsl_{c}_num_l', 0)
            })
        result = apply_hsl_specific(result, hsl_arr)

    # Lift/Gamma/Gain (3-way color wheels)
    lift = params.get('lift', {})
    if lift.get('a', 0) or lift.get('b', 0):
        result = apply_lift(result, lift.get('a', 0), lift.get('b', 0))
    gamma = params.get('gamma_wheel', {})
    if gamma.get('a', 0) or gamma.get('b', 0):
        result = apply_gamma(result, gamma.get('a', 0), gamma.get('b', 0))
    gain = params.get('gain', {})
    if gain.get('a', 0) or gain.get('b', 0):
        result = apply_gain(result, gain.get('a', 0), gain.get('b', 0))

    # Vignette
    if params.get('group_vignette_enabled', True):
        vig_amt = params.get('vignette', 0)
        vig_sz = params.get('vignette_size', 100)
        vig_rnd = params.get('vignette_roundness', 0)
        vig_fth = params.get('vignette_feather', 50)
        vig_exp = params.get('vignette_expos', 0)
        vig_hi = params.get('vignette_high', 50)
        
        if vig_amt != 0 or vig_exp != 0 or vig_hi != 0:
            result = apply_vignette(result, vig_amt, vig_sz, vig_rnd, vig_fth, vig_exp, vig_hi)

    # Custom curves (OKLab L channel master curve)
    curves_dict = params.get('curves') or {}
    master_pts = curves_dict.get('master')
    if master_pts and len(master_pts) >= 2:
        result = apply_curves(result, master_pts)

    return result


def apply_grading_pipeline(frame_rgb, mask, fg_params, bg_params, global_params=None):
    """
    Master grading pipeline — layered OKLab color grading.

    Args:
        frame_rgb:     np.array (H, W, 3) uint8 — RGB (0–255)
        mask:          np.array (H, W) float32 — alpha mask (0=BG, 1=FG). None = no mask.
        fg_params:     dict — foreground grading params
        bg_params:     dict — background grading params
        global_params: dict — applied to entire frame (optional)

    Returns:
        np.array (H, W, 3) uint8 — graded RGB (0–255)
    """
    # ── Null-param safety (deepest defense layer) ──
    fg_params = fg_params or {}
    bg_params = bg_params or {}
    global_params = global_params or {}
    h, w = frame_rgb.shape[:2]

    # Step 1: sRGB → OKLab
    oklab = srgb_to_oklab(frame_rgb)

    # Step 2 & 3: Grading Application (Global vs Masked)
    if mask is not None and (fg_params or bg_params):
        if mask.shape[:2] != (h, w):
            import cv2
            mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR)
        mask_3d = mask[..., np.newaxis]
        inv_mask_3d = 1.0 - mask_3d
        
        # Apply FG/BG grading to the RAW oklab frame independently
        fg_graded = _apply_params_to_oklab(oklab.copy(), fg_params) if fg_params else oklab
        bg_graded = _apply_params_to_oklab(oklab.copy(), bg_params) if bg_params else oklab
        
        # Blend FG+BG by mask
        oklab = fg_graded * mask_3d + bg_graded * inv_mask_3d
    else:
        # Global grading (entire frame)
        if global_params:
            oklab = _apply_params_to_oklab(oklab, global_params)

    # Step 4: OKLab → sRGB
    result_rgb = oklab_to_srgb(oklab)

    # Step 4.5: RGB Specific curves
    curves_dict = (global_params or {}).get('curves') or {}
    r_pts = curves_dict.get('red')
    g_pts = curves_dict.get('green')
    b_pts = curves_dict.get('blue')
    
    if r_pts or g_pts or b_pts:
        from ..advanced.grade_curves import apply_rgb_curves
        result_rgb = apply_rgb_curves(result_rgb, r_pts, g_pts, b_pts)

    # Step 5: RGB-space post-processing
    if global_params.get('group_adjust_enabled', True):
        sharpen_amount = max(
            (fg_params or {}).get('sharpen', 0),
            (bg_params or {}).get('sharpen', 0),
            (global_params or {}).get('sharpen', 0),
        )
        if sharpen_amount > 0:
            result_rgb = apply_sharpen(result_rgb, sharpen_amount)

        midtone_detail = max(
            (fg_params or {}).get('midtone_detail', 0),
            (bg_params or {}).get('midtone_detail', 0),
            (global_params or {}).get('midtone_detail', 0),
        )
        if abs(midtone_detail) > 0:
            result_rgb = apply_midtone_detail(result_rgb, midtone_detail)

    return result_rgb
