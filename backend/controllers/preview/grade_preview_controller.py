import os
import cv2
import base64
import numpy as np
import requests as http_requests
from flask import jsonify

_grading_uploaded = False

def _ensure_grading_uploaded(remote_url):
    global _grading_uploaded
    if _grading_uploaded:
        return True
    try:
        from controllers.cloud.upload_controller import _auto_upload_grading
        headers = {"Bypass-Tunnel-Reminder": "true", "User-Agent": "FrameRiot-Client"}
        result = _auto_upload_grading(remote_url, headers)
        if result:
            _grading_uploaded = True
        return result
    except Exception as e:
        print(f"[GRADE-PREVIEW] ⚠️ Grading upload check failed: {e}")
        return False

def grade_preview_controller(data):
    try:
        video_path = data.get('video_path')
        time_sec = float(data.get('time', 0))
        remote_url = (data.get('remote_url') or '').strip().rstrip('/')

        if not video_path or not os.path.exists(video_path):
            return jsonify({'success': False, 'error': 'Video not found'})

        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(time_sec * fps))
        ret, frame_bgr = cap.read()
        cap.release()

        if not ret or frame_bgr is None:
            return jsonify({'success': False, 'error': 'Could not read frame'})

        fg_params = data.get('fg_params') or {}
        bg_params = data.get('bg_params') or {}
        global_params = data.get('global_params') or {}
        mask_b64 = data.get('mask')

        if remote_url:
            try:
                _ensure_grading_uploaded(remote_url)

                _, frame_buffer = cv2.imencode('.jpg', frame_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
                frame_b64 = base64.b64encode(frame_buffer).decode('utf-8')

                headers = {
                    "Bypass-Tunnel-Reminder": "true",
                    "User-Agent": "FrameRiot-Client",
                    "Content-Type": "application/json"
                }
                cloud_payload = {
                    'frame': frame_b64,
                    'fg_params': fg_params,
                    'bg_params': bg_params,
                    'global_params': global_params,
                    'mask': mask_b64,
                }
                resp = http_requests.post(
                    f"{remote_url}/api/grade-preview",
                    json=cloud_payload,
                    headers=headers,
                    timeout=15
                )
                if resp.status_code == 200:
                    cloud_data = resp.json()
                    if cloud_data.get('success'):
                        return jsonify({
                            'success': True,
                            'graded_frame': cloud_data['graded_frame'],
                            'frame_shape': list(frame_bgr.shape[:2]),
                            'device': cloud_data.get('device', 'Cloud GPU'),
                        })
                    else:
                        print(f"[GRADE-PREVIEW] ⚠️ Cloud error: {cloud_data.get('error')}")
                else:
                    print(f"[GRADE-PREVIEW] ⚠️ Cloud HTTP {resp.status_code}")
            except Exception as cloud_err:
                print(f"[GRADE-PREVIEW] ⚠️ Cloud failed, falling back to local: {cloud_err}")

        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        mask = None
        if mask_b64:
            mask_bytes = base64.b64decode(mask_b64)
            mask_arr = np.frombuffer(mask_bytes, dtype=np.uint8)
            mask_img = cv2.imdecode(mask_arr, cv2.IMREAD_GRAYSCALE)
            if mask_img is not None:
                mask = mask_img.astype(np.float32) / 255.0

        try:
            from services.grading.core.grade_pipeline import apply_grading_pipeline
        except ImportError:
            apply_grading_pipeline = None

        if apply_grading_pipeline:
            graded_rgb = apply_grading_pipeline(frame_rgb, mask, fg_params, bg_params, global_params)
        else:
            graded_rgb = frame_rgb

        graded_bgr = cv2.cvtColor(graded_rgb, cv2.COLOR_RGB2BGR)
        _, buffer = cv2.imencode('.jpg', graded_bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])
        graded_b64 = base64.b64encode(buffer).decode('utf-8')

        return jsonify({
            'success': True,
            'graded_frame': graded_b64,
            'frame_shape': list(frame_bgr.shape[:2]),
            'device': 'local',
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)})
