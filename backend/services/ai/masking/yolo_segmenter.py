"""
═══════════════════════════════════════════════════════
YOLO Segmenter — Extract polygon masks via YOLO26-Seg
═══════════════════════════════════════════════════════
Single function: run_yolo_segmentation()
"""

import numpy as np
import cv2
import sys
import os

# Add parent dir so we can from services.ai import ai_tracker's ModelManager
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


def run_yolo_segmentation(frame, model_name='nano-seg', class_ids=None, conf_threshold=0.35):
    """
    Run YOLO26-Seg on a single frame and return detection results with polygon masks.

    Args:
        frame:          BGR numpy array (H, W, 3)
        model_name:     YOLO model variant ('nano-seg', 'small-seg', 'medium-seg', 'large-seg')
        class_ids:      List of COCO class IDs to filter (e.g. [0] for person). None = all classes.
        conf_threshold: Minimum confidence threshold (0.0 – 1.0)

    Returns:
        dict with keys:
            - 'detections': list of dicts, each with:
                - 'box':        [x1, y1, x2, y2] bounding box (int)
                - 'polygon':    list of [x, y] points (float) — segment contour
                - 'class_id':   int (COCO class ID)
                - 'class_name': str (e.g. 'person', 'car')
                - 'confidence': float
                - 'mask':       np.array (H, W) binary mask for this detection (uint8, 0 or 255)
            - 'frame_shape': [H, W]
    """
    from services.ai.ai_tracker import _model_manager

    model = _model_manager.get_model(model_name)

    # Run inference
    results = model(frame, conf=conf_threshold, verbose=False)

    detections = []
    h, w = frame.shape[:2]

    if results and len(results) > 0:
        result = results[0]
        boxes = result.boxes
        masks = result.masks if hasattr(result, 'masks') and result.masks is not None else None
        names = result.names  # {0: 'person', 1: 'bicycle', ...}

        for i in range(len(boxes)):
            cls_id = int(boxes.cls[i].item())
            conf = float(boxes.conf[i].item())

            # Apply class filter
            if class_ids is not None and len(class_ids) > 0 and cls_id not in class_ids:
                continue

            # Bounding box
            x1, y1, x2, y2 = boxes.xyxy[i].cpu().numpy().astype(int).tolist()

            # Polygon from segmentation mask
            polygon = []
            binary_mask = np.zeros((h, w), dtype=np.uint8)

            if masks is not None and i < len(masks):
                # masks.xy[i] gives polygon points as numpy array of shape (N, 2)
                if hasattr(masks, 'xy') and masks.xy is not None and i < len(masks.xy):
                    poly_pts = masks.xy[i]
                    if poly_pts is not None and len(poly_pts) > 0:
                        polygon = poly_pts.tolist()  # [[x, y], [x, y], ...]
                        # Draw polygon onto binary mask
                        pts = np.array(poly_pts, dtype=np.int32).reshape((-1, 1, 2))
                        cv2.fillPoly(binary_mask, [pts], 255)

                # Fallback: use masks.data (tensor of shape [N, H_mask, W_mask])
                elif hasattr(masks, 'data') and masks.data is not None:
                    mask_tensor = masks.data[i].cpu().numpy()
                    # Resize mask to frame size
                    resized = cv2.resize(mask_tensor, (w, h), interpolation=cv2.INTER_NEAREST)
                    binary_mask = (resized > 0.5).astype(np.uint8) * 255
                    # Extract contour as polygon
                    contours, _ = cv2.findContours(binary_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    if contours:
                        largest = max(contours, key=cv2.contourArea)
                        polygon = largest.reshape(-1, 2).tolist()

            detections.append({
                'box': [x1, y1, x2, y2],
                'polygon': polygon,
                'class_id': cls_id,
                'class_name': names.get(cls_id, f'class_{cls_id}'),
                'confidence': round(conf, 4),
                'mask': binary_mask,
            })

    return {
        'detections': detections,
        'frame_shape': [h, w],
    }
