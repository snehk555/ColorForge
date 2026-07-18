"""
═══════════════════════════════════════════════════════
Grade: Midtone Detail — Local contrast (Clarity/Texture)
═══════════════════════════════════════════════════════
"""

import numpy as np
import cv2


def apply_midtone_detail(rgb_frame, amount=0):
    """
    Enhance midtone local contrast (like Lightroom Clarity/Texture).
    Uses high-pass filter overlay technique. Operates in RGB space.
    amount: -100 (smooth) to +100 (crunchy detail)
    """
    if abs(amount) < 0.5:
        return rgb_frame
    gray = cv2.cvtColor(rgb_frame, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    blurred = cv2.GaussianBlur(gray, (0, 0), 15)
    highpass = gray - blurred
    # Apply only to midtones
    midtone_mask = 1.0 - 2.0 * np.abs(gray - 0.5)
    midtone_mask = np.clip(midtone_mask, 0.0, 1.0)
    detail = highpass * midtone_mask * (amount / 100.0) * 0.8
    detail_3ch = detail[..., np.newaxis]
    result = rgb_frame.astype(np.float32) + detail_3ch * 255.0
    return np.clip(result, 0, 255).astype(np.uint8)
