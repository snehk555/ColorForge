import os
import cv2
import base64
import numpy as np
import requests as http_requests
from flask import jsonify

def mask_frame_controller(data):
    """Controller logic for masking video frames (YOLO, SAM3, Hybrid)"""
    try:
        video_path = data.get('video_path')
        time_sec = float(data.get('time', 0))
        mode = data.get('mode', 'yolo')
        remote_url = (data.get('remote_url') or '').strip().rstrip('/')

        # ═══ CLOUD MODE: Forward to Colab GPU ═══
        if remote_url:
            try:
                headers = {
                    "Bypass-Tunnel-Reminder": "true",
                    "User-Agent": "FrameRiot-Client",
                    "Content-Type": "application/json",
                }
                if not video_path or not os.path.exists(video_path):
                    return jsonify({'success': False, 'error': 'Video not found locally for frame extraction'})

                cap = cv2.VideoCapture(video_path)
                fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(time_sec * fps))
                ret, frame = cap.read()
                cap.release()

                if not ret or frame is None:
                    return jsonify({'success': False, 'error': 'Could not read frame for cloud masking'})

                _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
                frame_b64 = base64.b64encode(buffer).decode('utf-8')

                cloud_payload = {
                    'frame': frame_b64,
                    'mode': mode,
                    'yolo_config': data.get('yolo_config', {}),
                    'sam3_config': data.get('sam3_config', {}),
                    'sam3_prompts': data.get('sam3_prompts', {}),
                }
                resp = http_requests.post(
                    f"{remote_url}/api/mask-frame",
                    json=cloud_payload,
                    headers=headers,
                    timeout=60,
                )
                if resp.status_code == 200:
                    result = resp.json()
                    if result.get('success'):
                        print(f'[MASK] ✅ Cloud mask generated ({mode}) on Colab GPU')
                        return jsonify(result)
                    else:
                        print(f'[MASK] ⚠️ Cloud mask failed: {result.get("error")}')
                        raise ConnectionError(result.get('error', 'Cloud mask error'))
                else:
                    raise ConnectionError(f'Cloud HTTP {resp.status_code}')

            except Exception as cloud_err:
                print(f'[MASK] ⚠️ Cloud masking failed: {cloud_err}')
                print(f'[MASK] 🔄 Falling back to LOCAL masking (this will use PC CPU/RAM)...')

        # ═══ LOCAL MODE: Process on PC ═══
        if not video_path or not os.path.exists(video_path):
            return jsonify({'success': False, 'error': 'Video not found'})

        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(time_sec * fps))
        ret, frame = cap.read()
        cap.release()

        if not ret or frame is None:
            return jsonify({'success': False, 'error': 'Could not read frame'})

        mask = None
        detections = []

        if mode == 'yolo':
            from services.ai.masking.yolo_segmenter import run_yolo_segmentation
            yolo_cfg = data.get('yolo_config', {})
            result = run_yolo_segmentation(
                frame,
                model_name=yolo_cfg.get('model_name', 'nano-seg'),
                class_ids=yolo_cfg.get('class_ids', [0]),
                conf_threshold=yolo_cfg.get('conf_threshold', 0.35),
            )
            h, w = frame.shape[:2]
            mask = np.zeros((h, w), dtype=np.float32)
            for det in result['detections']:
                mask = np.maximum(mask, det['mask'].astype(np.float32) / 255.0)
            detections = [{k: v for k, v in d.items() if k != 'mask'} for d in result['detections']]

        elif mode == 'sam3':
            from services.ai.masking.sam3_segmenter import run_sam3_segmentation
            prompts = data.get('sam3_prompts', {})
            sam3_cfg = data.get('sam3_config', {})
            result = run_sam3_segmentation(
                frame,
                prompts=prompts,
                model_name=sam3_cfg.get('model_name', 'sam3-base'),
            )
            mask = result['best_mask'].astype(np.float32) / 255.0

        elif mode == 'hybrid':
            from services.ai.masking.hybrid_masker import run_hybrid_mask
            result = run_hybrid_mask(
                frame,
                yolo_config=data.get('yolo_config'),
                sam3_config=data.get('sam3_config'),
            )
            mask = result['combined_mask']
            detections = [{k: v for k, v in d.items() if k != 'mask'} for d in result.get('yolo_detections', [])]

        mask_uint8 = (mask * 255).astype(np.uint8)
        _, buffer = cv2.imencode('.png', mask_uint8)
        mask_b64 = base64.b64encode(buffer).decode('utf-8')

        fallback_msg = ' (local fallback)' if remote_url else ''
        return jsonify({
            'success': True,
            'mask': mask_b64,
            'mode': mode,
            'detections': detections,
            'frame_shape': list(frame.shape[:2]),
            'device': f'local{fallback_msg}',
        })

    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)})


def sam3_prompt_controller(data):
    """Controller logic for interactive SAM3 segmentation"""
    try:
        video_path = data.get('video_path')
        time_sec = float(data.get('time', 0))

        if not video_path or not os.path.exists(video_path):
            return jsonify({'success': False, 'error': 'Video not found'})

        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(time_sec * fps))
        ret, frame = cap.read()
        cap.release()

        if not ret or frame is None:
            return jsonify({'success': False, 'error': 'Could not read frame'})

        from services.ai.masking.sam3_segmenter import run_sam3_segmentation

        prompts = {}
        if data.get('points'):
            prompts['points'] = data['points']
        if data.get('boxes'):
            prompts['boxes'] = data['boxes']

        if not prompts:
            return jsonify({'success': False, 'error': 'No prompts provided (points or boxes required)'})

        model_name = data.get('model_name', 'sam3-base')
        result = run_sam3_segmentation(frame, prompts=prompts, model_name=model_name)

        mask = result['best_mask']
        _, buffer = cv2.imencode('.png', mask)
        mask_b64 = base64.b64encode(buffer).decode('utf-8')

        all_masks_b64 = []
        for m in result['masks']:
            _, buf = cv2.imencode('.png', m)
            all_masks_b64.append(base64.b64encode(buf).decode('utf-8'))

        return jsonify({
            'success': True,
            'best_mask': mask_b64,
            'all_masks': all_masks_b64,
            'scores': result['scores'],
            'num_masks': len(result['masks']),
            'frame_shape': result['frame_shape'],
        })

    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)})
