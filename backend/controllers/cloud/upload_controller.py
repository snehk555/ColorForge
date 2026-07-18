import os
import time
import subprocess
import requests
import json
from threading import Thread
from flask import jsonify

DYNAMIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'outputs', 'dynamic')
os.makedirs(DYNAMIC_DIR, exist_ok=True)

# Active cloud upload jobs
_cloud_jobs = {}
_uploaded_tracker_hash = None  # Hash of last uploaded ai_tracker.py
_uploaded_grading_hash = None  # Hash of last uploaded grading module

def _auto_upload_tracker(remote_url, headers, job_id=None):
    """Upload ai_tracker.py to Colab if not already uploaded (hash check)."""
    global _uploaded_tracker_hash
    import hashlib
    tracker_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'services', 'ai', 'ai_tracker.py')
    if not os.path.exists(tracker_path):
        print(f"[CLOUD-UPLOAD] ⚠️ ai_tracker.py not found at {tracker_path}")
        return False
    try:
        with open(tracker_path, 'r', encoding='utf-8') as f:
            code = f.read()
        file_hash = hashlib.md5(code.encode()).hexdigest()[:12]
        if file_hash == _uploaded_tracker_hash:
            print(f"[CLOUD-UPLOAD] ✅ ai_tracker.py already on Colab (hash={file_hash})")
            return True
        if job_id and job_id in _cloud_jobs:
            _cloud_jobs[job_id]['message'] = '📤 Uploading ai_tracker.py to Cloud GPU...'
        resp = requests.post(
            f"{remote_url}/api/upload-tracker",
            data=code.encode('utf-8'),
            headers={**headers, 'Content-Type': 'text/plain'},
            timeout=30
        )
        if resp.status_code == 200 and resp.json().get('success'):
            _uploaded_tracker_hash = file_hash
            print(f"[CLOUD-UPLOAD] ✅ ai_tracker.py uploaded ({len(code)/1024:.1f}KB, hash={file_hash})")
            return True
        else:
            print(f"[CLOUD-UPLOAD] ⚠️ Upload failed: {resp.text[:200]}")
            return False
    except Exception as e:
        print(f"[CLOUD-UPLOAD] ⚠️ Auto-upload error: {e}")
        return False

def _auto_upload_grading(remote_url, headers):
    """Zip the backend/grading folder and upload to Colab for remote grading."""
    global _uploaded_grading_hash
    import hashlib, zipfile, io
    grading_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'services', 'grading')
    if not os.path.exists(grading_dir):
        print(f"[CLOUD-UPLOAD] ⚠️ grading folder not found at {grading_dir}")
        return False
    try:
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(grading_dir):
                dirs[:] = [d for d in dirs if d != '__pycache__']
                for f in files:
                    if f.endswith('.pyc'):
                        continue
                    filepath = os.path.join(root, f)
                    arcname = os.path.relpath(filepath, grading_dir)
                    zf.write(filepath, arcname)
        zip_data = zip_buffer.getvalue()
        file_hash = hashlib.md5(zip_data).hexdigest()[:12]
        if file_hash == _uploaded_grading_hash:
            print(f"[CLOUD-UPLOAD] ✅ grading module already on Colab (hash={file_hash})")
            return True
        resp = requests.post(
            f"{remote_url}/api/upload-grading",
            data=zip_data,
            headers={**headers, 'Content-Type': 'application/octet-stream'},
            timeout=30
        )
        if resp.status_code == 200 and resp.json().get('success'):
            _uploaded_grading_hash = file_hash
            print(f"[CLOUD-UPLOAD] ✅ grading module uploaded ({len(zip_data)/1024:.1f}KB, hash={file_hash})")
            return True
        else:
            print(f"[CLOUD-UPLOAD] ⚠️ Grading upload failed: {resp.text[:200]}")
            return False
    except Exception as e:
        print(f"[CLOUD-UPLOAD] ⚠️ Grading auto-upload error: {e}")
        return False

def _run_cloud_upload(job_id, video_path, remote_url, start_time, end_time, config):
    """Background thread: cut → upload → poll → return keyframes."""
    try:
        duration = end_time - start_time
        if duration <= 0:
            duration = 10  # default 10s

        base = os.path.splitext(os.path.basename(video_path))[0]
        temp_clip = os.path.join(DYNAMIC_DIR, f"{base}_cloud_clip.mp4")

        _cloud_jobs[job_id]['message'] = f'✂️ Cutting {duration:.1f}s clip (original quality)...'
        _cloud_jobs[job_id]['progress'] = 5

        ffmpeg_cmd = [
            'ffmpeg', '-y',
            '-ss', str(start_time),
            '-i', video_path,
            '-t', str(duration),
            '-c:v', 'libx264',
            '-preset', 'ultrafast',
            '-crf', '18',
            '-an',
            '-movflags', '+faststart',
            temp_clip
        ]
        proc = subprocess.run(ffmpeg_cmd, capture_output=True, timeout=300)
        if proc.returncode != 0:
            err_msg = proc.stderr.decode('utf-8', errors='replace')[-200:]
            _cloud_jobs[job_id]['status'] = 'error'
            _cloud_jobs[job_id]['message'] = f'ffmpeg error: {err_msg}'
            return

        file_size = os.path.getsize(temp_clip) / (1024 * 1024)
        print(f"[CLOUD-UPLOAD] ✂️ Cut clip: {file_size:.1f}MB")

        headers = {
            "Bypass-Tunnel-Reminder": "true",
            "User-Agent": "FrameRiot-Client"
        }

        if not _auto_upload_tracker(remote_url, headers, job_id):
            time.sleep(2)
            _cloud_jobs[job_id]['message'] = '📤 Retrying ai_tracker.py upload...'
            if not _auto_upload_tracker(remote_url, headers, job_id):
                _cloud_jobs[job_id]['status'] = 'error'
                _cloud_jobs[job_id]['message'] = '❌ ai_tracker.py upload failed! Check Colab URL and try again.'
                try:
                    os.remove(temp_clip)
                except:
                    pass
                return

        _auto_upload_grading(remote_url, headers)

        _cloud_jobs[job_id]['status'] = 'uploading'
        _cloud_jobs[job_id]['message'] = f'📤 Uploading {file_size:.1f}MB to Cloud GPU...'
        _cloud_jobs[job_id]['progress'] = 15

        upload_url = f"{remote_url}/api/track-video"
        config['start_time'] = 0
        config['end_time'] = duration

        with open(temp_clip, 'rb') as f:
            resp = requests.post(
                upload_url,
                files={'video': ('clip.mp4', f, 'video/mp4')},
                data={'config': json.dumps(config)},
                headers=headers,
                timeout=120
            )

        try:
            os.remove(temp_clip)
        except:
            pass

        if resp.status_code != 200:
            _cloud_jobs[job_id]['status'] = 'error'
            _cloud_jobs[job_id]['message'] = f'Upload failed: HTTP {resp.status_code}'
            return

        resp_data = resp.json()
        if not resp_data.get('success'):
            _cloud_jobs[job_id]['status'] = 'error'
            _cloud_jobs[job_id]['message'] = f"Cloud error: {resp_data.get('error', 'Unknown')}"
            return

        colab_job_id = resp_data['job_id']
        engine = resp_data.get('engine', 'Cloud GPU')

        _cloud_jobs[job_id]['status'] = 'tracking'
        _cloud_jobs[job_id]['message'] = f'🎯 {engine} processing...'
        _cloud_jobs[job_id]['progress'] = 25
        _cloud_jobs[job_id]['colab_job_id'] = colab_job_id

        poll_url = f"{remote_url}/api/job-status/{colab_job_id}"
        max_polls = 600
        poll_interval = 0.5

        for i in range(max_polls):
            time.sleep(poll_interval)
            try:
                poll_resp = requests.get(poll_url, headers=headers, timeout=10)
                if poll_resp.status_code != 200:
                    continue

                poll_data = poll_resp.json()
                status = poll_data.get('status', '')
                colab_progress = poll_data.get('progress', 0)

                mapped_progress = 25 + int(colab_progress * 0.74)
                _cloud_jobs[job_id]['progress'] = min(99, mapped_progress)
                _cloud_jobs[job_id]['message'] = poll_data.get('message', f'Processing... {colab_progress}%')

                if poll_data.get('stats'):
                    stats = poll_data['stats']
                    stats['device'] = 'Cloud GPU'
                    _cloud_jobs[job_id]['stats'] = stats

                if poll_data.get('live_box'):
                    _cloud_jobs[job_id]['live_box'] = poll_data['live_box']

                if status in ('done', 'error', 'cancelled'):
                    cloud_kfs = poll_data.get('keyframes', [])
                    adjusted_kfs = []
                    for kf in cloud_kfs:
                        adj_kf = dict(kf)
                        adj_kf['time'] = round(kf['time'] + start_time, 3)
                        adjusted_kfs.append(adj_kf)

                    _cloud_jobs[job_id]['keyframes'] = adjusted_kfs
                    _cloud_jobs[job_id]['status'] = status
                    _cloud_jobs[job_id]['progress'] = 100 if status == 'done' else _cloud_jobs[job_id]['progress']
                    _cloud_jobs[job_id]['message'] = poll_data.get('message', 'Done')

                    if poll_data.get('stats'):
                        _cloud_jobs[job_id]['stats'] = poll_data['stats']
                        _cloud_jobs[job_id]['stats']['device'] = 'Cloud GPU'

                    print(f"[CLOUD-UPLOAD] ✅ Job done — {len(adjusted_kfs)} KF")
                    return

            except requests.exceptions.RequestException:
                continue

        _cloud_jobs[job_id]['status'] = 'error'
        _cloud_jobs[job_id]['message'] = 'Timeout: Colab did not finish in 5 minutes'

    except Exception as e:
        import traceback; traceback.print_exc()
        _cloud_jobs[job_id]['status'] = 'error'
        _cloud_jobs[job_id]['message'] = f'Error: {str(e)}'

def cloud_track_upload_controller(data):
    try:
        video_path = data.get('video_path')
        remote_url = data.get('remote_url', '').strip().rstrip('/')
        start_time = float(data.get('start_time', 0))
        end_time = float(data.get('end_time', 0))
        config = data.get('config', {})

        if not video_path or not os.path.exists(video_path):
            return jsonify({"success": False, "error": "Video file not found"})
        if not remote_url:
            return jsonify({"success": False, "error": "No Cloud GPU URL provided"})

        job_id = f"cu_{int(time.time()) % 100000}"

        if len(_cloud_jobs) > 50:
            keys_to_remove = list(_cloud_jobs.keys())[:-50]
            for k in keys_to_remove:
                _cloud_jobs.pop(k, None)

        _cloud_jobs[job_id] = {
            'status': 'cutting',
            'progress': 0,
            'message': '✂️ Cutting video segment...',
            'keyframes': [], 'stats': {},
            'remote_url': remote_url,
            'colab_job_id': None,
        }

        Thread(target=_run_cloud_upload, args=(
            job_id, video_path, remote_url, start_time, end_time, config
        ), daemon=True).start()

        return jsonify({"success": True, "job_id": job_id, "engine": "⚡ Cloud Upload"})

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

def cloud_job_status_controller(job_id):
    if job_id not in _cloud_jobs:
        return jsonify({"success": False, "error": "Job not found"})
    job = _cloud_jobs[job_id]
    return jsonify({
        "success": True,
        "status": job['status'],
        "progress": job['progress'],
        "message": job['message'],
        "keyframes": job.get('keyframes', []),
        "stats": job.get('stats', {}),
        "live_box": job.get('live_box'),
    })

def cloud_job_cancel_controller(job_id):
    if job_id not in _cloud_jobs:
        return jsonify({"success": False, "error": "Job not found"})
    job = _cloud_jobs[job_id]
    job['status'] = 'cancelled'
    job['message'] = '🛑 Cancelled by user'
    colab_jid = job.get('colab_job_id')
    remote_url = job.get('remote_url')
    if colab_jid and remote_url:
        try:
            headers = {"Bypass-Tunnel-Reminder": "true", "User-Agent": "FrameRiot-Client"}
            requests.post(f"{remote_url}/api/cancel-job/{colab_jid}",
                         headers=headers, timeout=5)
            print(f"[CLOUD-UPLOAD] 🛑 Cancel sent to Colab job {colab_jid}")
        except Exception:
            pass
    return jsonify({"success": True})
