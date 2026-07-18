"""
═══════════════════════════════════════════════════════
Grade: Sharpen — Unsharp mask sharpening (RGB space)
═══════════════════════════════════════════════════════
Single function: apply_sharpen()
"""

import numpy as np
import cv2


def apply_sharpen(rgb_frame, amount):
    """
    Apply unsharp mask sharpening to an RGB frame.
    Operates in RGB space (not OKLab) because sharpening is edge-based.

    Args:
        rgb_frame: np.array (H, W, 3) uint8 — RGB frame (0–255)
        amount:    float — sharpening strength (0 = none, 50 = moderate, 100 = strong)

    Returns:
        np.array (H, W, 3) uint8 — sharpened RGB frame
    """
    if amount < 0.5:
        return rgb_frame

    # Unsharp mask: original + factor * (original - blurred)
    sigma = 1.0 + amount / 50.0  # 1.0 to 3.0
    factor = amount / 100.0 * 1.5  # 0.0 to 1.5

    blurred = cv2.GaussianBlur(rgb_frame, (0, 0), sigma)
    sharpened = cv2.addWeighted(rgb_frame, 1.0 + factor, blurred, -factor, 0)
    return np.clip(sharpened, 0, 255).astype(np.uint8)
