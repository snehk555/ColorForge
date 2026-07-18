import os
import sys
import uuid
import shutil
import subprocess
import cv2
import numpy as np
import requests as http_requests
from threading import Thread
from flask import jsonify

_grade_jobs = {}

def _safe_float(val, default=0.0):
    try:
        return float(val) if val is not None and val != '' else default
    except (ValueError, TypeError):
        return default

def _mux_audio(video_only_path, original_video_path, final_output_path, start_time=0.0):
    if not shutil.which('ffmpeg'):
        print('[GRADE-EXPORT] ⚠️ FFmpeg not in PATH — output will be silent')
        if video_only_path != final_output_path:
            shutil.move(video_only_path, final_output_path)
        return final_output_path

    try:
        cmd = [
            'ffmpeg', '-y',
            '-i', video_only_path,
            '-ss', str(start_time), '-i', original_video_path,
            '-map', '0:v:0',
            '-map', '1:a:0?',
            '-c:v', 'copy',
            '-c:a', 'aac',
            '-shortest',
            final_output_path,
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=300)
        if result.returncode == 0 and os.path.exists(final_output_path):
            try:
                os.remove(video_only_path)
            except OSError:
                pass
            return final_output_path
        else:
            err = result.stderr.decode('utf-8', errors='replace')[-200:]
            print(f'[GRADE-EXPORT] ⚠️ FFmpeg mux failed: {err}')
            if video_only_path != final_output_path:
                shutil.move(video_only_path, final_output_path)
            return final_output_path
    except Exception as e:
        print(f'[GRADE-EXPORT] ⚠️ Audio mux error: {e}')
        if video_only_path != final_output_path:
            try:
                shutil.move(video_only_path, final_output_path)
            except OSError:
                pass
        return final_output_path

def _run_grade_export(job_id, video_path, start_time, end_time, mask_b64,
                      mask_mode, mask_config, fg_params, bg_params, global_params, quality,
                      encoder_mode='auto', quality_overrides=None):
    import base64
    try:
        from services.grading.core.grade_pipeline import apply_grading_pipeline
    except ImportError:
        pass

    job = _grade_jobs[job_id]

    fg_params = fg_params or {}
    bg_params = bg_params or {}
    global_params = global_params or {}

    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            job['error'] = 'Could not open video'
            job['status'] = 'failed'
            return

        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        if w <= 0 or h <= 0:
            job['error'] = f'Invalid video dimensions: {w}x{h}'
            job['status'] = 'failed'
            cap.release()
            return

        start_time = max(0.0, _safe_float(start_time, 0.0))
        end_time = _safe_float(end_time, 0.0)
        if end_time <= 0:
            end_time = total_frames / fps
        if end_time <= start_time:
            end_time = total_frames / fps

        start_frame = int(start_time * fps)
        end_frame = min(int(end_time * fps), total_frames)
        frame_count = max(1, end_frame - start_frame)

        output_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'outputs')
        os.makedirs(output_dir, exist_ok=True)
        base = os.path.splitext(os.path.basename(video_path))[0]
        video_only_path = os.path.join(output_dir, f'{base}_graded_{job_id}_tmp.mp4')
        final_output_path = os.path.join(output_dir, f'{base}_graded_{job_id}.mp4')

        from controllers.export.dynamic_controller import build_video_encoder_args
        qname = (quality or {}).get('quality_name', 'high')
        enc_args, enc_label, qp = build_video_encoder_args(
            encoder_mode or 'auto', qname, quality_overrides
        )
        print(f'[GRADE-EXPORT] 🎬 Encoder: {enc_label}')

        enc_w = w if w % 2 == 0 else w - 1
        enc_h = h if h % 2 == 0 else h - 1

        ffmpeg_cmd = [
            'ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
            '-s', f'{enc_w}x{enc_h}', '-r', str(fps), '-i', 'pipe:0',
        ] + enc_args + ['-an', video_only_path]

        ffmpeg_proc = subprocess.Popen(
            ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )

        if ffmpeg_proc.poll() is not None:
            job['error'] = 'Could not start FFmpeg encoder'
            job['status'] = 'failed'
            cap.release()
            return

        static_mask = None
        if mask_b64:
            try:
                mask_bytes = base64.b64decode(mask_b64)
                mask_arr = np.frombuffer(mask_bytes, dtype=np.uint8)
                mask_img = cv2.imdecode(mask_arr, cv2.IMREAD_GRAYSCALE)
                if mask_img is not None:
                    static_mask = mask_img.astype(np.float32) / 255.0
            except Exception as mask_err:
                print(f'[GRADE-EXPORT] ⚠️ Mask decode failed: {mask_err}')

        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        processed = 0

        rgb_buffer = np.empty((h, w, 3), dtype=np.uint8)
        bgr_buffer = np.empty((h, w, 3), dtype=np.uint8)

        dynamic_mask_mode = mask_mode if mask_mode in ('yolo', 'sam3', 'hybrid') else None
        mask_interval = int((mask_config or {}).get('mask_interval', 5))
        yolo_model_obj = None
        last_dynamic_mask = static_mask

        if dynamic_mask_mode == 'yolo' or dynamic_mask_mode == 'hybrid':
            try:
                from services.ai.ai_tracker import _model_manager
                yolo_model_obj = _model_manager.get_model(
                    (mask_config or {}).get('model_name', 'nano-seg')
                )
                print(f'[GRADE-EXPORT] 🎯 Dynamic masking enabled (mode={dynamic_mask_mode}, interval={mask_interval} frames)')
            except Exception as model_err:
                print(f'[GRADE-EXPORT] ⚠️ Could not load YOLO model: {model_err}, using static mask')
                dynamic_mask_mode = None

        if dynamic_mask_mode == 'sam3':
            try:
                from services.ai.masking.sam3_segmenter import run_sam3_segmentation
                print(f'[GRADE-EXPORT] 🎯 Dynamic SAM3 masking enabled (interval={mask_interval} frames)')
            except Exception as model_err:
                print(f'[GRADE-EXPORT] ⚠️ Could not load SAM3: {model_err}, using static mask')
                dynamic_mask_mode = None

        for i in range(frame_count):
            if job.get('cancelled'):
                job['status'] = 'cancelled'
                break

            ret, frame_bgr = cap.read()
            if not ret:
                break

            cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB, dst=rgb_buffer)

            mask = static_mask
            if dynamic_mask_mode and (i % mask_interval == 0):
                try:
                    if dynamic_mask_mode == 'yolo' and yolo_model_obj is not None:
                        yolo_cls = (mask_config or {}).get('class_ids', [0])
                        yolo_conf = float((mask_config or {}).get('conf_threshold', 0.35))
                        results = yolo_model_obj(frame_bgr, conf=yolo_conf, verbose=False)
                        if results and len(results) > 0:
                            result = results[0]
                            new_mask = np.zeros((h, w), dtype=np.float32)
                            if hasattr(result, 'masks') and result.masks is not None:
                                mask_data = result.masks.data
                                for mi in range(mask_data.shape[0]):
                                    cls_id = int(result.boxes.cls[mi].item()) if mi < len(result.boxes.cls) else -1
                                    if yolo_cls and cls_id not in yolo_cls:
                                        continue
                                    mask_np = mask_data[mi].cpu().numpy()
                                    resized = cv2.resize(mask_np, (w, h), interpolation=cv2.INTER_NEAREST)
                                    new_mask = np.maximum(new_mask, (resized > 0.5).astype(np.float32))
                            last_dynamic_mask = new_mask
                        mask = last_dynamic_mask

                    elif dynamic_mask_mode == 'sam3':
                        from services.ai.masking.sam3_segmenter import run_sam3_segmentation
                        sam3_prompts = (mask_config or {}).get('sam3_prompts', {})
                        if not sam3_prompts:
                            sam3_prompts = {'text': (mask_config or {}).get('text_prompt', 'person')}
                        result = run_sam3_segmentation(frame_bgr, prompts=sam3_prompts)
                        last_dynamic_mask = result['best_mask'].astype(np.float32) / 255.0
                        mask = last_dynamic_mask

                    elif dynamic_mask_mode == 'hybrid' and yolo_model_obj is not None:
                        yolo_cls = (mask_config or {}).get('class_ids', [0])
                        yolo_conf = float((mask_config or {}).get('conf_threshold', 0.35))
                        results = yolo_model_obj(frame_bgr, conf=yolo_conf, verbose=False)
                        new_mask = np.zeros((h, w), dtype=np.float32)
                        if results and len(results) > 0 and hasattr(results[0], 'masks') and results[0].masks is not None:
                            mask_data = results[0].masks.data
                            for mi in range(mask_data.shape[0]):
                                cls_id = int(results[0].boxes.cls[mi].item()) if mi < len(results[0].boxes.cls) else -1
                                if yolo_cls and cls_id not in yolo_cls:
                                    continue
                                mask_np = mask_data[mi].cpu().numpy()
                                resized = cv2.resize(mask_np, (w, h), interpolation=cv2.INTER_NEAREST)
                                new_mask = np.maximum(new_mask, (resized > 0.5).astype(np.float32))
                        last_dynamic_mask = new_mask
                        mask = last_dynamic_mask

                except Exception as seg_err:
                    print(f'[GRADE-EXPORT] ⚠️ Dynamic mask frame {i} error: {seg_err}')
                    mask = last_dynamic_mask
            elif dynamic_mask_mode:
                mask = last_dynamic_mask

            graded_rgb = apply_grading_pipeline(rgb_buffer, mask, fg_params, bg_params, global_params)

            cv2.cvtColor(graded_rgb, cv2.COLOR_RGB2BGR, dst=bgr_buffer)
            if enc_w != w or enc_h != h:
                out_frame = cv2.resize(bgr_buffer, (enc_w, enc_h))
            else:
                out_frame = bgr_buffer
            try:
                ffmpeg_proc.stdin.write(out_frame.tobytes())
            except BrokenPipeError:
                break

            processed += 1
            if processed % 10 == 0 or processed == frame_count:
                job['progress'] = round(processed / frame_count * 100, 1)
                job['frames_done'] = processed

        cap.release()
        ffmpeg_proc.stdin.close()
        ffmpeg_proc.communicate(timeout=300)
        print(f'[GRADE-EXPORT] ✅ FFmpeg pipe done — {processed} frames, encoder: {enc_label}')

        if job.get('cancelled'):
            try:
                os.remove(video_only_path)
            except OSError:
                pass
            return

        job['message'] = 'Muxing audio...'
        final_path = _mux_audio(video_only_path, video_path, final_output_path, start_time)

        job['status'] = 'done'
        job['output_path'] = final_path
        job['progress'] = 100
        print(f'[GRADE-EXPORT] ✅ Job {job_id} complete: {final_path}')

    except Exception as e:
        import traceback
        traceback.print_exc()
        job['error'] = str(e)
        job['status'] = 'failed'

def _run_cloud_grade_export(job_id, remote_url, data, video_path, cloud_video_path):
    import time
    job = _grade_jobs[job_id]
    headers = {"Bypass-Tunnel-Reminder": "true", "User-Agent": "FrameRiot-Client", "Content-Type": "application/json"}

    try:
        try:
            from controllers.cloud.upload_controller import _auto_upload_grading
        except ImportError:
            _auto_upload_grading = None
            
        if _auto_upload_grading:
            _auto_upload_grading(remote_url, {"Bypass-Tunnel-Reminder": "true", "User-Agent": "FrameRiot-Client"})

        cloud_data_payload = {**data}
        if cloud_video_path:
            cloud_data_payload['video_path'] = cloud_video_path
            print(f'[GRADE-EXPORT] 📂 Using Drive path for Colab: {cloud_video_path}')
        cloud_data_payload.pop('remote_url', None)
        cloud_data_payload.pop('cloud_video_path', None)

        resp = http_requests.post(
            f"{remote_url}/api/grade-export",
            json=cloud_data_payload,
            headers=headers,
            timeout=60
        )
        if resp.status_code != 200:
            raise ConnectionError(f'Cloud HTTP {resp.status_code}')

        cloud_data = resp.json()
        if not cloud_data.get('success'):
            raise ConnectionError(cloud_data.get('error', 'Unknown cloud error'))

        cloud_job_id = cloud_data['job_id']
        job['message'] = f'🎨 Cloud GPU grading: {cloud_job_id}'

        consecutive_failures = 0
        for _ in range(1200):
            time.sleep(0.5)
            if job.get('cancelled'):
                try:
                    http_requests.post(f"{remote_url}/api/cancel-export/{cloud_job_id}", headers=headers, timeout=5)
                except Exception:
                    pass
                job['status'] = 'cancelled'
                return
            try:
                poll = http_requests.get(f"{remote_url}/api/grade-status?job_id={cloud_job_id}", headers=headers, timeout=10)
                if poll.status_code != 200:
                    consecutive_failures += 1
                    if consecutive_failures >= 20:
                        raise ConnectionError(f'Cloud unreachable ({consecutive_failures} consecutive failures)')
                    continue
                consecutive_failures = 0
                pd = poll.json()
                job['progress'] = pd.get('progress', 0)
                job['frames_done'] = pd.get('frames_done', 0)
                status = pd.get('status', '')
                if status == 'done':
                    job['status'] = 'done'
                    job['output_path'] = pd.get('output_path', 'saved on Drive')
                    job['progress'] = 100
                    print(f'[GRADE-EXPORT] ✅ Cloud job done: {job["output_path"]}')
                    return
                elif status in ('failed', 'cancelled'):
                    raise ConnectionError(pd.get('error', 'Cloud export failed'))
            except http_requests.exceptions.RequestException:
                consecutive_failures += 1
                if consecutive_failures >= 20:
                    raise ConnectionError(f'Cloud connection lost ({consecutive_failures} failures)')
                continue

        raise ConnectionError('Cloud export timed out (10 min)')

    except Exception as cloud_err:
        print(f'[GRADE-EXPORT] ⚠️ Cloud failed: {cloud_err}')
        print(f'[GRADE-EXPORT] 🔄 Auto-falling back to LOCAL processing...')
        job['message'] = f'☁️→💻 Cloud failed, processing locally...'
        job['progress'] = 0
        job['frames_done'] = 0

        if not video_path or not os.path.exists(video_path):
            job['error'] = f'Cloud failed ({cloud_err}) and video not found locally'
            job['status'] = 'failed'
            return

        _run_grade_export(
            job_id, video_path,
            _safe_float(data.get('start_time'), 0.0),
            _safe_float(data.get('end_time'), 0.0),
            data.get('mask'),
            data.get('mask_mode', 'static'),
            data.get('mask_config') or {},
            data.get('fg_params') or {},
            data.get('bg_params') or {},
            data.get('global_params') or {},
            data.get('quality') or {},
            data.get('encoder_mode', 'auto'),
            data.get('quality_overrides') or {},
        )

def grade_export_controller(data):
    try:
        video_path = data.get('video_path')
        remote_url = (data.get('remote_url') or '').strip().rstrip('/')

        job_id = str(uuid.uuid4())[:8]
        _grade_jobs[job_id] = {
            'status': 'running',
            'progress': 0,
            'frames_done': 0,
            'error': None,
            'output_path': None,
            'cancelled': False,
            'message': '',
        }

        if remote_url:
            cloud_video_path = (data.get('cloud_video_path') or '').strip()
            thread = Thread(target=_run_cloud_grade_export, args=(job_id, remote_url, data, video_path, cloud_video_path))
            thread.daemon = True
            thread.start()
            return jsonify({
                'success': True,
                'job_id': job_id,
                'message': f'Grading export started on Cloud GPU [{job_id}]',
                'device': 'cloud',
            })

        if not video_path or not os.path.exists(video_path):
            return jsonify({'success': False, 'error': 'Video not found'})

        thread = Thread(target=_run_grade_export, args=(
            job_id, video_path,
            _safe_float(data.get('start_time'), 0.0),
            _safe_float(data.get('end_time'), 0.0),
            data.get('mask'),
            data.get('mask_mode', 'static'),
            data.get('mask_config') or {},
            data.get('fg_params') or {},
            data.get('bg_params') or {},
            data.get('global_params') or {},
            data.get('quality') or {},
            data.get('encoder_mode', 'auto'),
            data.get('quality_overrides') or {},
        ))
        thread.daemon = True
        thread.start()

        return jsonify({
            'success': True,
            'job_id': job_id,
            'message': f'Grading export started [{job_id}]',
            'device': 'local',
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

def grade_status_controller(job_id):
    if not job_id or job_id not in _grade_jobs:
        return jsonify({'success': False, 'error': 'Job not found'})
    job = _grade_jobs[job_id]
    return jsonify({
        'success': True,
        'status': job['status'],
        'progress': job['progress'],
        'frames_done': job.get('frames_done', 0),
        'error': job.get('error'),
        'output_path': job.get('output_path'),
        'message': job.get('message', ''),
    })
