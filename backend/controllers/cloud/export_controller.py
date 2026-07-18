import os
import time
import hashlib
import requests
import json
import shutil
import subprocess
import zipfile
import io
from threading import Thread
from flask import jsonify

DYNAMIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'outputs', 'dynamic')
os.makedirs(DYNAMIC_DIR, exist_ok=True)

# Active export jobs
_export_jobs = {}
_uploaded_exporter_hash = None  # Hash of last uploaded colab_exporter.py


def _resolve_exporter_path():
    """Support both legacy and new ColorForge folder layouts."""
    backend_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    candidates = [
        os.path.join(backend_root, 'colab_exporter.py'),
        os.path.join(backend_root, 'colab', 'colab_exporter.py'),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return candidates[0]


def _auto_upload_exporter(remote_url, headers, job_id=None):
    """Upload colab_exporter.py to Colab if not already uploaded (hash check)."""
    global _uploaded_exporter_hash
    exporter_path = _resolve_exporter_path()
    if not os.path.exists(exporter_path):
        print(f"[CLOUD-EXPORT] ⚠️ colab_exporter.py not found at {exporter_path}")
        return False
    try:
        with open(exporter_path, 'r', encoding='utf-8') as f:
            code = f.read()
        file_hash = hashlib.md5(code.encode()).hexdigest()[:12]
        if file_hash == _uploaded_exporter_hash:
            print(f"[CLOUD-EXPORT] ✅ colab_exporter.py already on Colab (hash={file_hash})")
            return True
        if job_id and job_id in _export_jobs:
            _export_jobs[job_id]['message'] = '📤 Uploading export engine to Cloud GPU...'
        resp = requests.post(
            f"{remote_url}/api/upload-exporter",
            data=code.encode('utf-8'),
            headers={**headers, 'Content-Type': 'text/plain'},
            timeout=15
        )
        if resp.status_code == 200 and resp.json().get('success'):
            _uploaded_exporter_hash = file_hash
            print(f"[CLOUD-EXPORT] ✅ colab_exporter.py uploaded ({len(code)/1024:.1f}KB, hash={file_hash})")
            return True
        else:
            print(f"[CLOUD-EXPORT] ⚠️ Upload failed: {resp.text[:200]}")
            return False
    except Exception as e:
        print(f"[CLOUD-EXPORT] ⚠️ Auto-upload error: {e}")
        return False


def _detect_local_gpu():
    """Detect if local PC has NVIDIA GPU with NVENC encoder."""
    info = {'has_gpu': False, 'gpu_name': None, 'h264_nvenc': False, 'hevc_nvenc': False}
    # Check nvidia-smi
    if shutil.which('nvidia-smi'):
        try:
            result = subprocess.run(['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'],
                                    capture_output=True, text=True, timeout=5)
            if result.returncode == 0 and result.stdout.strip():
                info['has_gpu'] = True
                info['gpu_name'] = result.stdout.strip().split('\n')[0]
        except Exception:
            pass
    # Check FFmpeg encoders
    if shutil.which('ffmpeg'):
        try:
            result = subprocess.run(['ffmpeg', '-hide_banner', '-encoders'],
                                    capture_output=True, text=True, timeout=5)
            output = result.stdout + result.stderr
            info['h264_nvenc'] = 'h264_nvenc' in output
            info['hevc_nvenc'] = 'hevc_nvenc' in output
        except Exception:
            pass
    if not info['has_gpu']:
        info['h264_nvenc'] = False
        info['hevc_nvenc'] = False
    return info

def detect_hardware_controller(remote_url):
    local = _detect_local_gpu()
    colab_info = {'connected': False, 'device': None, 'gpu_name': None}
    if remote_url:
        try:
            headers = {"Bypass-Tunnel-Reminder": "true", "User-Agent": "FrameRiot-Client"}
            resp = requests.get(remote_url, headers=headers, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                colab_info['connected'] = True
                colab_info['device'] = data.get('device', 'cpu')
                colab_info['gpu_name'] = data.get('gpu_name', 'Unknown')
        except Exception:
            pass
    return jsonify({
        "success": True,
        "local": local,
        "colab": colab_info,
    })


def _run_cloud_export(job_id, remote_url, config):
    """Background: upload exporter → send config → poll results."""
    try:
        headers = {"Bypass-Tunnel-Reminder": "true", "User-Agent": "FrameRiot-Client"}
        try:
            from controllers.cloud.upload_controller import _auto_upload_grading, _auto_upload_tracker
            _auto_upload_tracker(remote_url, headers, job_id)
            _auto_upload_grading(remote_url, headers)
        except Exception as grading_upload_err:
            print(f"[CLOUD-EXPORT] ⚠️ dependency upload skipped: {grading_upload_err}")

        _export_jobs[job_id]['message'] = '📤 Syncing export engine...'
        _export_jobs[job_id]['progress'] = 5
        if not _auto_upload_exporter(remote_url, headers, job_id):
            _export_jobs[job_id]['status'] = 'error'
            _export_jobs[job_id]['message'] = 'Failed to upload export engine to Colab'
            return

        _export_jobs[job_id]['message'] = '📤 Sending export configuration...'
        _export_jobs[job_id]['progress'] = 10

        resp = requests.post(
            f"{remote_url}/api/start-export",
            json={'config': config},
            headers=headers,
            timeout=30
        )

        if resp.status_code != 200:
            _export_jobs[job_id]['status'] = 'error'
            _export_jobs[job_id]['message'] = f'Cloud error: HTTP {resp.status_code}'
            return

        resp_data = resp.json()
        if not resp_data.get('success'):
            _export_jobs[job_id]['status'] = 'error'
            _export_jobs[job_id]['message'] = f"Cloud error: {resp_data.get('error', 'Unknown')}"
            return

        colab_job_id = resp_data['job_id']
        _export_jobs[job_id]['status'] = 'exporting'
        _export_jobs[job_id]['message'] = f'🎬 {resp_data.get("engine", "Cloud GPU")} exporting...'
        _export_jobs[job_id]['progress'] = 15
        _export_jobs[job_id]['colab_job_id'] = colab_job_id

        poll_url = f"{remote_url}/api/export-status/{colab_job_id}"
        max_polls = 1200
        poll_interval = 1.0

        for i in range(max_polls):
            time.sleep(poll_interval)

            if _export_jobs[job_id]['status'] == 'cancelled':
                return

            try:
                poll_resp = requests.get(poll_url, headers=headers, timeout=10)
                if poll_resp.status_code != 200:
                    continue

                poll_data = poll_resp.json()
                if not poll_data.get('success'):
                    continue

                status = poll_data.get('status', '')
                colab_progress = poll_data.get('progress', 0)

                mapped_progress = 15 + int(colab_progress * 0.84)
                _export_jobs[job_id]['progress'] = min(99, mapped_progress)
                _export_jobs[job_id]['message'] = poll_data.get('message', f'Exporting... {colab_progress}%')

                if poll_data.get('stats'):
                    _export_jobs[job_id]['stats'] = poll_data['stats']

                if status in ('done', 'error', 'cancelled'):
                    _export_jobs[job_id]['status'] = status
                    _export_jobs[job_id]['progress'] = 100 if status == 'done' else _export_jobs[job_id]['progress']
                    _export_jobs[job_id]['message'] = poll_data.get('message', 'Done')
                    _export_jobs[job_id]['output'] = poll_data.get('output')

                    if poll_data.get('stats'):
                        _export_jobs[job_id]['stats'] = poll_data['stats']

                    out = poll_data.get('output', {})
                    print(f"[CLOUD-EXPORT] ✅ Export done — {out.get('size_mb', '?')}MB, {out.get('encoder', '?')}")
                    return

            except requests.exceptions.RequestException:
                continue

        _export_jobs[job_id]['status'] = 'error'
        _export_jobs[job_id]['message'] = 'Timeout: Colab export did not finish in 10 minutes'

    except Exception as e:
        import traceback; traceback.print_exc()
        _export_jobs[job_id]['status'] = 'error'
        _export_jobs[job_id]['message'] = f'Error: {str(e)}'

def smart_export_controller(data):
    try:
        hardware_mode = data.get('hardware_mode', 'cloud')
        remote_url = data.get('remote_url', '').strip().rstrip('/')
        config = data.get('config', {})

        if hardware_mode == 'local':
            return jsonify({
                "success": True,
                "route": "local",
                "message": "Use local CPU export (existing pipeline)"
            })

        if hardware_mode == 'auto':
            local_info = _detect_local_gpu()
            if local_info.get('has_gpu') and (local_info.get('h264_nvenc') or local_info.get('hevc_nvenc')):
                return jsonify({
                    "success": True,
                    "route": "local",
                    "message": f"Local GPU detected: {local_info.get('gpu_name', 'NVIDIA')}"
                })
            if not remote_url:
                return jsonify({
                    "success": True,
                    "route": "local",
                    "message": "No Cloud GPU URL — using local CPU"
                })

        if not remote_url:
            return jsonify({"success": False, "error": "No Cloud GPU URL provided"})

        job_id = f"ce_{int(time.time()) % 100000}"

        if len(_export_jobs) > 50:
            keys_to_remove = list(_export_jobs.keys())[:-50]
            for k in keys_to_remove:
                _export_jobs.pop(k, None)

        _export_jobs[job_id] = {
            'status': 'starting',
            'progress': 0,
            'message': '☁️ Starting Cloud GPU export...',
            'output': None, 'stats': {},
            'remote_url': remote_url,
            'colab_job_id': None,
        }

        Thread(target=_run_cloud_export, args=(
            job_id, remote_url, config
        ), daemon=True).start()

        return jsonify({"success": True, "job_id": job_id, "route": "cloud", "engine": "☁️ Cloud GPU Export"})

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


def cloud_export_status_controller(job_id):
    if job_id not in _export_jobs:
        return jsonify({"success": False, "error": "Job not found"})
    job = _export_jobs[job_id]
    return jsonify({
        "success": True,
        "status": job['status'],
        "progress": job['progress'],
        "message": job['message'],
        "output": job.get('output'),
        "stats": job.get('stats', {}),
    })

def cloud_export_cancel_controller(job_id):
    if job_id not in _export_jobs:
        return jsonify({"success": False, "error": "Job not found"})
    job = _export_jobs[job_id]
    job['status'] = 'cancelled'
    job['message'] = '🛑 Cancelled by user'
    colab_jid = job.get('colab_job_id')
    remote_url = job.get('remote_url')
    if colab_jid and remote_url:
        try:
            headers = {"Bypass-Tunnel-Reminder": "true", "User-Agent": "FrameRiot-Client"}
            requests.post(f"{remote_url}/api/cancel-export/{colab_jid}",
                          headers=headers, timeout=5)
        except Exception:
            pass
    return jsonify({"success": True})


def smart_batch_export_controller(data):
    try:
        remote_url = data.get('remote_url', '').strip().rstrip('/')
        gpu_config = data.get('config', {})
        video_path = data.get('video_path', '')
        mode = data.get('mode', 'separate')

        if not remote_url:
            return jsonify({"success": False, "error": "No Cloud GPU URL"})
        if not video_path:
            return jsonify({"success": False, "error": "No video path"})

        base = os.path.splitext(os.path.basename(video_path))[0]
        json_path = os.path.join(DYNAMIC_DIR, f"{base}_dynamic.json")
        if not os.path.exists(json_path):
            return jsonify({"success": False, "error": f"No dynamic clips JSON saved! ({base}_dynamic.json)"})

        with open(json_path, 'r', encoding='utf-8') as f:
            clips = json.load(f)
        if not clips:
            return jsonify({"success": False, "error": "No clips in JSON"})

        gpu_config['export_type'] = 'batch'
        gpu_config['clips'] = clips
        gpu_config['mode'] = mode

        job_id = f"be_{int(time.time()) % 100000}"
        _export_jobs[job_id] = {
            'status': 'starting', 'progress': 0,
            'message': f'☁️ Batch export — {len(clips)} clips ({mode})...',
            'output': None, 'stats': {},
            'remote_url': remote_url, 'colab_job_id': None,
        }

        Thread(target=_run_cloud_export, args=(
            job_id, remote_url, gpu_config
        ), daemon=True).start()

        return jsonify({
            "success": True, "job_id": job_id, "route": "cloud",
            "engine": f"☁️ Batch GPU ({len(clips)} clips, {mode})"
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


def smart_segment_export_controller(data):
    try:
        remote_url = data.get('remote_url', '').strip().rstrip('/')
        gpu_config = data.get('config', {})
        video_path = data.get('video_path', '')
        clip_number = data.get('clip_number')

        if not remote_url:
            return jsonify({"success": False, "error": "No Cloud GPU URL"})
        if not video_path:
            return jsonify({"success": False, "error": "No video path"})

        base = os.path.splitext(os.path.basename(video_path))[0]
        json_path = os.path.join(DYNAMIC_DIR, f"{base}_segment.json")
        if not os.path.exists(json_path):
            return jsonify({"success": False, "error": f"No segment clips JSON saved! ({base}_segment.json)"})

        with open(json_path, 'r', encoding='utf-8') as f:
            clips = json.load(f)
        if not clips:
            return jsonify({"success": False, "error": "No segment clips in JSON"})

        if clip_number is not None:
            clip = next((item for item in clips if int(item.get('clip_number', 0) or 0) == int(clip_number)), None)
            if clip is None:
                return jsonify({"success": False, "error": f"Segment clip #{clip_number} not found"})
        else:
            clip = clips[0]

        if clip.get('output_blocks'):
            output_blocks = clip.get('output_blocks', [])
            active_blocks = [block for block in output_blocks if not block.get('deleted') and not block.get('removed')]
            if not active_blocks:
                return jsonify({"success": False, "error": "No KEEP blocks in saved segment clip"})
            gpu_config['export_type'] = 'segment'
            gpu_config['output_blocks'] = output_blocks
            gpu_config['source_keyframes'] = clip.get('source_keyframes') or clip.get('keyframes', [])
            gpu_config['keyframes'] = gpu_config['source_keyframes']
            gpu_config['segments'] = [
                {
                    'start': block.get('source_start'),
                    'end': block.get('source_end'),
                    'state': 'keep',
                    'audio_enabled': block.get('audio_enabled', True),
                    'instance_id': block.get('instance_id'),
                }
                for block in active_blocks
            ]
            gpu_config['player'] = clip.get('player', gpu_config.get('player', {}))
            gpu_config['aspect'] = clip.get('aspect', gpu_config.get('aspect', 9/16))
            gpu_config['start_time'] = clip.get('start_time', gpu_config.get('start_time'))
            gpu_config['end_time'] = clip.get('end_time', gpu_config.get('end_time'))
            clip_quality = clip.get('quality', {})
            gpu_config['quality_name'] = gpu_config.get('quality_name', clip_quality.get('quality_name', 'high'))
            gpu_config['resolution'] = gpu_config.get('resolution', clip_quality.get('resolution', '1080p'))
            gpu_config['custom_resolution'] = gpu_config.get('custom_resolution', clip_quality.get('custom_resolution', ''))
            gpu_config['smooth_enabled'] = clip.get('smooth_enabled', gpu_config.get('smooth_enabled', True))
            gpu_config['smooth_strength'] = clip.get('smooth_strength', gpu_config.get('smooth_strength', 0.85))
            gpu_config['jitter_enabled'] = clip.get('jitter_enabled', gpu_config.get('jitter_enabled', False))
            gpu_config['jitter_deadzone'] = clip.get('jitter_deadzone', gpu_config.get('jitter_deadzone', 3))
            gpu_config['easing'] = clip.get('easing', gpu_config.get('easing', 'ease_out_cubic'))
            gpu_config['grading'] = clip.get('grading') or gpu_config.get('grading')

            job_id = f"se_{int(time.time()) % 100000}"
            _export_jobs[job_id] = {
                'status': 'starting', 'progress': 0,
                'message': f'☁️ Segment cut #{clip.get("clip_number", 1)} — {len(active_blocks)} KEEP blocks...',
                'output': None, 'stats': {},
                'remote_url': remote_url, 'colab_job_id': None,
            }

            Thread(target=_run_cloud_export, args=(
                job_id, remote_url, gpu_config
            ), daemon=True).start()

            return jsonify({
                "success": True, "job_id": job_id, "route": "cloud",
                "engine": f"☁️ Segment Cut GPU ({len(active_blocks)} blocks)"
            })
        dyn_keyframes = clip.get('keyframes', [])
        cut_removed_kfs = clip.get('cut_removed_kfs', [])
        audio_levels = clip.get('audio_levels', [])
        cut_removed_audio = clip.get('cut_removed_audio', [])

        kf_segments = []
        for i in range(len(dyn_keyframes)):
            if f"kf_{i}" in cut_removed_kfs:
                continue
            kf = dyn_keyframes[i]
            next_time = dyn_keyframes[i + 1]['time'] if i + 1 < len(dyn_keyframes) else kf['time'] + 0.5
            last_seg = kf_segments[-1] if kf_segments else None
            if last_seg and abs(last_seg['end'] - kf['time']) < 0.05:
                last_seg['end'] = next_time
            else:
                kf_segments.append({'start': kf['time'], 'end': next_time, 'state': 'keep'})

        segments = []
        if audio_levels:
            audio_segs = []
            seg_start = seg_end = None
            for i, level in enumerate(audio_levels):
                if f"audio_{i}" not in cut_removed_audio:
                    if seg_start is None:
                        seg_start = level['time']
                    seg_end = level['end_time']
                else:
                    if seg_start is not None:
                        audio_segs.append({'start': seg_start, 'end': seg_end})
                        seg_start = seg_end = None
            if seg_start is not None:
                audio_segs.append({'start': seg_start, 'end': seg_end})
            for kf_seg in kf_segments:
                for audio_seg in audio_segs:
                    os_ = max(kf_seg['start'], audio_seg['start'])
                    oe = min(kf_seg['end'], audio_seg['end'])
                    if oe > os_ + 0.05:
                        segments.append({'start': os_, 'end': oe, 'state': 'keep'})
        else:
            segments = kf_segments

        if not segments:
            return jsonify({"success": False, "error": "No KEEP segments after reconstruction"})

        kept_keyframes = [dyn_keyframes[i] for i in range(len(dyn_keyframes))
                          if f"kf_{i}" not in cut_removed_kfs]

        gpu_config['export_type'] = 'segment'
        gpu_config['segments'] = segments
        gpu_config['keyframes'] = kept_keyframes
        gpu_config['player'] = clip.get('player', gpu_config.get('player', {}))
        gpu_config['aspect'] = clip.get('aspect', gpu_config.get('aspect', 9/16))
        gpu_config['start_time'] = clip.get('start_time', gpu_config.get('start_time'))
        gpu_config['end_time'] = clip.get('end_time', gpu_config.get('end_time'))
        clip_quality = clip.get('quality', {})
        gpu_config['quality_name'] = gpu_config.get('quality_name', clip_quality.get('quality_name', 'high'))
        gpu_config['resolution'] = gpu_config.get('resolution', clip_quality.get('resolution', '1080p'))
        gpu_config['custom_resolution'] = gpu_config.get('custom_resolution', clip_quality.get('custom_resolution', ''))
        gpu_config['smooth_enabled'] = clip.get('smooth_enabled', gpu_config.get('smooth_enabled', True))
        gpu_config['smooth_strength'] = clip.get('smooth_strength', gpu_config.get('smooth_strength', 0.85))
        gpu_config['jitter_enabled'] = clip.get('jitter_enabled', gpu_config.get('jitter_enabled', False))
        gpu_config['jitter_deadzone'] = clip.get('jitter_deadzone', gpu_config.get('jitter_deadzone', 3))
        gpu_config['easing'] = clip.get('easing', gpu_config.get('easing', 'ease_out_cubic'))
        gpu_config['grading'] = clip.get('grading') or gpu_config.get('grading')

        job_id = f"se_{int(time.time()) % 100000}"
        _export_jobs[job_id] = {
            'status': 'starting', 'progress': 0,
            'message': f'☁️ Segment cut #{clip.get("clip_number", 1)} — {len(segments)} KEEP segments...',
            'output': None, 'stats': {},
            'remote_url': remote_url, 'colab_job_id': None,
        }

        Thread(target=_run_cloud_export, args=(
            job_id, remote_url, gpu_config
        ), daemon=True).start()

        return jsonify({
            "success": True, "job_id": job_id, "route": "cloud",
            "engine": f"☁️ Segment Cut GPU ({len(segments)} segs)"
        })
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})
