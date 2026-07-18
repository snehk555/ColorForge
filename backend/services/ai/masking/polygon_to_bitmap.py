"""
═══════════════════════════════════════════════════════
Polygon to Bitmap — Convert polygon points to alpha mask
═══════════════════════════════════════════════════════
Single function: polygon_to_bitmap()
"""

import numpy as np
import cv2


def polygon_to_bitmap(polygons, frame_shape, feather_px=0):
    """
    Convert a list of polygons into a single binary alpha mask bitmap.

    Args:
        polygons:    list of polygons, each polygon is a list of [x, y] points
                     e.g. [[[100,200], [150,200], [150,300], [100,300]], ...]
        frame_shape: tuple (H, W) — dimensions of the output mask
        feather_px:  int — Gaussian blur radius for soft edge feathering (0 = hard edges)

    Returns:
        np.array (H, W) float32 — alpha mask where 1.0 = foreground, 0.0 = background
    """
    h, w = frame_shape[:2]
    mask = np.zeros((h, w), dtype=np.uint8)

    for polygon in polygons:
        if polygon is None or len(polygon) < 3:
            continue
        pts = np.array(polygon, dtype=np.int32).reshape((-1, 1, 2))
        cv2.fillPoly(mask, [pts], 255)

    # Convert to float (0.0 – 1.0)
    result = mask.astype(np.float32) / 255.0

    # Apply feathering (soft edges)
    if feather_px > 0:
        # Kernel size must be odd
        k = feather_px * 2 + 1
        result = cv2.GaussianBlur(result, (k, k), 0)

    return result
