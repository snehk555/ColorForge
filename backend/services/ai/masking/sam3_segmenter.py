"""
═══════════════════════════════════════════════════════
SAM3 Segmenter — Interactive prompt-based segmentation
═══════════════════════════════════════════════════════
Single function: run_sam3_segmentation()

SAM3 supports:
  - Point prompts (click dots on canvas with +/- labels)
  - Box prompts (draw bounding boxes)
  - Text prompts (PCS — Promptable Concept Segmentation)
  - Combined prompts
"""

import numpy as np
import cv2


def run_sam3_segmentation(frame, prompts, model_name='sam3'):
    """
    Run SAM3 on a single frame with interactive prompts.

    Args:
        frame:       BGR numpy array (H, W, 3)
        prompts:     dict with optional keys:
                     - 'points': list of [x, y, label]  (label: 1=foreground, 0=background)
                     - 'boxes':  list of [x1, y1, x2, y2]
                     - 'text':   str — text prompt for PCS (e.g. 'person', 'car')
        model_name:  str — 'sam3' (single model)

    Returns:
        dict with keys:
            - 'masks':       list of np.array (H, W) binary masks (uint8, 0 or 255)
            - 'scores':      list of float confidence scores
            - 'best_mask':   np.array — the highest-scoring mask (uint8, 0 or 255)
            - 'frame_shape': [H, W]
    """
    from .sam3_model_manager import _sam3_manager

    model = _sam3_manager.get_model(model_name)
    h, w = frame.shape[:2]

    masks_out = []
    scores_out = []

    # ── Text Prompt (PCS) ──
    if 'text' in prompts and prompts['text']:
        try:
            results = model(frame, texts=prompts['text'], verbose=False)
            if results and len(results) > 0:
                result = results[0]
                if hasattr(result, 'masks') and result.masks is not None:
                    for i in range(result.masks.data.shape[0]):
                        mask_np = result.masks.data[i].cpu().numpy()
                        resized = cv2.resize(mask_np, (w, h), interpolation=cv2.INTER_NEAREST)
                        binary = (resized > 0.5).astype(np.uint8) * 255
                        masks_out.append(binary)
                        score = float(result.boxes.conf[i].item()) if hasattr(result, 'boxes') and result.boxes is not None and i < len(result.boxes.conf) else 1.0
                        scores_out.append(score)
        except Exception as e:
            print(f"[SAM3] ⚠️ Text prompt failed: {e}. Falling back to point/box.")

    # ── Point / Box Prompts ──
    if not masks_out:
        kwargs = {'source': frame, 'verbose': False}

        if 'points' in prompts and prompts['points']:
            pts = prompts['points']
            kwargs['points'] = [[p[0], p[1]] for p in pts]
            kwargs['labels'] = [int(p[2]) for p in pts]

        if 'boxes' in prompts and prompts['boxes']:
            kwargs['bboxes'] = prompts['boxes']

        if len(kwargs) > 2:  # Has actual prompts beyond source+verbose
            results = model(**kwargs)
            if results and len(results) > 0:
                result = results[0]
                if hasattr(result, 'masks') and result.masks is not None:
                    mask_data = result.masks.data
                    for i in range(mask_data.shape[0]):
                        mask_np = mask_data[i].cpu().numpy()
                        resized = cv2.resize(mask_np, (w, h), interpolation=cv2.INTER_NEAREST)
                        binary = (resized > 0.5).astype(np.uint8) * 255
                        masks_out.append(binary)
                        score = 1.0
                        if hasattr(result, 'boxes') and result.boxes is not None and i < len(result.boxes.conf):
                            score = float(result.boxes.conf[i].item())
                        scores_out.append(score)

    # Best mask
    best_mask = np.zeros((h, w), dtype=np.uint8)
    if masks_out:
        best_idx = int(np.argmax(scores_out))
        best_mask = masks_out[best_idx]

    return {
        'masks': masks_out,
        'scores': scores_out,
        'best_mask': best_mask,
        'frame_shape': [h, w],
    }
