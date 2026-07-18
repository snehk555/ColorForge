"""
═══════════════════════════════════════════════════════
Hybrid Masker — YOLO26 rough detection → SAM3 refinement
═══════════════════════════════════════════════════════
Single function: run_hybrid_mask()
"""

import numpy as np
import cv2


def run_hybrid_mask(frame, yolo_config=None, sam3_config=None):
    """
    Two-stage masking pipeline:
      1. YOLO26-Seg detects objects and gets bounding boxes
      2. SAM3 uses those boxes as prompts for pixel-perfect refinement

    Args:
        frame:       BGR numpy array (H, W, 3)
        yolo_config: dict with optional keys:
                     - 'model_name':     str (default 'nano-seg')
                     - 'class_ids':      list of int (default [0] = person)
                     - 'conf_threshold': float (default 0.35)
        sam3_config: dict with optional keys:
                     - 'model_name':     str (default 'sam3-base')

    Returns:
        dict with keys:
            - 'combined_mask':  np.array (H, W) float32 — merged refined mask (0.0–1.0)
            - 'yolo_detections': list of dicts from YOLO stage
            - 'individual_masks': list of np.array — one per detected object
            - 'frame_shape':    [H, W]
    """
    from .yolo_segmenter import run_yolo_segmentation
    from .sam3_segmenter import run_sam3_segmentation

    # Defaults
    yolo_cfg = yolo_config or {}
    sam3_cfg = sam3_config or {}

    yolo_model = yolo_cfg.get('model_name', 'nano-seg')
    class_ids = yolo_cfg.get('class_ids', [0])
    conf_thresh = yolo_cfg.get('conf_threshold', 0.35)
    sam3_model = sam3_cfg.get('model_name', 'sam3-base')

    h, w = frame.shape[:2]

    # ── Stage 1: YOLO26-Seg ──
    yolo_result = run_yolo_segmentation(
        frame,
        model_name=yolo_model,
        class_ids=class_ids,
        conf_threshold=conf_thresh,
    )

    detections = yolo_result['detections']

    if not detections:
        return {
            'combined_mask': np.zeros((h, w), dtype=np.float32),
            'yolo_detections': [],
            'individual_masks': [],
            'frame_shape': [h, w],
        }

    # ── Stage 2: SAM3 refinement using YOLO boxes as prompts ──
    boxes = [det['box'] for det in detections]

    sam3_result = run_sam3_segmentation(
        frame,
        prompts={'boxes': boxes},
        model_name=sam3_model,
    )

    # Collect individual masks
    individual_masks = sam3_result.get('masks', [])

    # If SAM3 didn't return masks (fallback), use YOLO masks
    if not individual_masks:
        individual_masks = [det['mask'] for det in detections]

    # ── Merge all masks into one combined mask ──
    combined = np.zeros((h, w), dtype=np.float32)
    for mask in individual_masks:
        if mask is not None and mask.shape == (h, w):
            combined = np.maximum(combined, mask.astype(np.float32) / 255.0)

    return {
        'combined_mask': combined,
        'yolo_detections': detections,
        'individual_masks': individual_masks,
        'frame_shape': [h, w],
    }
