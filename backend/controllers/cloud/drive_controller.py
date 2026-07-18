import time
import requests
import json
import os
import hashlib
from threading import Thread
from flask import jsonify

# Active drive tracking jobs
_drive_jobs = {}
_uploaded_tracker_hash_drive = None  # Hash of last uploaded ai_tracker.py


def _auto_upload_tracker_drive(remote_url, headers):
    """Upload ai_tracker.py to Colab if not already uploaded (hash check)."""
    global _uploaded_tracker_hash_drive
    
    tracker_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'services', 'ai', 'ai_tracker.py')
    if not os.path.exists(tracker_path):
        print(f"[CLOUD-DRIVE] ⚠️ ai_tracker.py not found at {tracker_path}")
        return False
    try:
        with open(tracker_path, 'r', encoding='utf-8') as f:
            code = f.read()
        file_hash = hashlib.md5(code.encode()).hexdigest()[:12]
        if file_hash == _uploaded_tracker_hash_drive:
            print(f"[CLOUD-DRIVE] ✅ ai_tracker.py already on Colab (hash={file_hash})")
            return True
        print(f"[CLOUD-DRIVE] 📤 Uploading ai_tracker.py ({len(code)/1024:.1f}KB) to {remote_url}...")
        resp = requests.post(
            f"{remote_url}/api/upload-tracker",
            data=code.encode('utf-8'),
            headers={**headers, 'Content-Type': 'text/plain'},
            timeout=30  # Increased timeout for slow Localtunnel
        )
        if resp.status_code == 200 and resp.json().get('success'):
            _uploaded_tracker_hash_drive = file_hash
            print(f"[CLOUD-DRIVE] ✅ ai_tracker.py uploaded ({len(code)/1024:.1f}KB)")
            return True
        print(f"[CLOUD-DRIVE] ⚠️ Upload failed: HTTP {resp.status_code} — {resp.text[:200]}")
        return False
    except Exception as e:
        print(f"[CLOUD-DRIVE] ⚠️ Auto-upload error: {e}")
        return False

def _run_drive_tracking(job_id, remote_url, drive_path, start_time, end_time, config):
    """Background: send Drive path to Colab → poll results."""
    try:
        headers = {"Bypass-Tunnel-Reminder": "true", "User-Agent": "FrameRiot-Client"}

        # Auto-upload ai_tracker.py to Colab (one-time per session) — MUST succeed
        _drive_jobs[job_id]['message'] = '📤 Uploading ai_tracker.py to Cloud GPU...'
        if not _auto_upload_tracker_drive(remote_url, headers):
            # Retry once after 2 seconds
            time.sleep(2)
            _drive_jobs[job_id]['message'] = '📤 Retrying ai_tracker.py upload...'
            if not _auto_upload_tracker_drive(remote_url, headers):
                _drive_jobs[job_id]['status'] = 'error'
                _drive_jobs[job_id]['message'] = '❌ ai_tracker.py upload failed! Check Colab URL and try again.'
                return

        # Send request to Colab
        _drive_jobs[job_id]['message'] = '📁 Requesting Cloud GPU to process Drive video...'
        _drive_jobs[job_id]['progress'] = 10

        config['start_time'] = start_time
        config['end_time'] = end_time

        resp = requests.post(
            f"{remote_url}/api/track-drive-video",
            json={'drive_path': drive_path, 'config': config},
            headers=headers,
            timeout=30
        )

        if resp.status_code != 200:
            _drive_jobs[job_id]['status'] = 'error'
            _drive_jobs[job_id]['message'] = f'Cloud error: HTTP {resp.status_code}'
            return

        resp_data = resp.json()
        if not resp_data.get('success'):
            error_msg = resp_data.get('error', 'Unknown')
            available = resp_data.get('available_videos', [])
            if available:
                error_msg += f"\n📁 Available videos: {', '.join(available)}"
            _drive_jobs[job_id]['status'] = 'error'
            _drive_jobs[job_id]['message'] = error_msg
            return

        colab_job_id = resp_data['job_id']
        _drive_jobs[job_id]['status'] = 'tracking'
        _drive_jobs[job_id]['message'] = f'🎯 {resp_data.get("engine", "Cloud GPU")} processing...'
        _drive_jobs[job_id]['progress'] = 15
        _drive_jobs[job_id]['colab_job_id'] = colab_job_id  # Store for cancel

        # Poll for results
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

                mapped_progress = 15 + int(colab_progress * 0.84)
                _drive_jobs[job_id]['progress'] = min(99, mapped_progress)
                _drive_jobs[job_id]['message'] = poll_data.get('message', f'Processing... {colab_progress}%')

                if poll_data.get('stats'):
                    stats = poll_data['stats']
                    stats['device'] = 'Cloud GPU (Drive)'
                    _drive_jobs[job_id]['stats'] = stats

                # Pass through live_box for ghost overlay
                if poll_data.get('live_box'):
                    _drive_jobs[job_id]['live_box'] = poll_data['live_box']

                if status in ('done', 'error', 'cancelled'):
                    _drive_jobs[job_id]['keyframes'] = poll_data.get('keyframes', [])
                    _drive_jobs[job_id]['status'] = status
                    _drive_jobs[job_id]['progress'] = 100 if status == 'done' else _drive_jobs[job_id]['progress']
                    _drive_jobs[job_id]['message'] = poll_data.get('message', 'Done')

                    if poll_data.get('stats'):
                        _drive_jobs[job_id]['stats'] = poll_data['stats']
                        _drive_jobs[job_id]['stats']['device'] = 'Cloud GPU (Drive)'

                    kf_count = len(poll_data.get('keyframes', []))
                    print(f"[CLOUD-DRIVE] ✅ Job done — {kf_count} KF")
                    return

            except requests.exceptions.RequestException:
                continue

        _drive_jobs[job_id]['status'] = 'error'
        _drive_jobs[job_id]['message'] = 'Timeout: Colab did not finish in 5 minutes'

    except Exception as e:
        import traceback; traceback.print_exc()
        _drive_jobs[job_id]['status'] = 'error'
        _drive_jobs[job_id]['message'] = f'Error: {str(e)}'

def cloud_track_drive_controller(data):
    try:
        remote_url = data.get('remote_url', '').strip().rstrip('/')
        drive_path = data.get('drive_path', '').strip()
        start_time = float(data.get('start_time', 0))
        end_time = float(data.get('end_time', 0))
        config = data.get('config', {})

        if not remote_url:
            return jsonify({"success": False, "error": "No Cloud GPU URL provided"})
        if not drive_path:
            return jsonify({"success": False, "error": "No Drive video path provided"})

        job_id = f"cd_{int(time.time()) % 100000}"
        _drive_jobs[job_id] = {
            'status': 'starting',
            'progress': 0,
            'message': '📁 Sending Drive path to Cloud GPU...',
            'keyframes': [], 'stats': {},
            'remote_url': remote_url,
            'colab_job_id': None,
        }

        Thread(target=_run_drive_tracking, args=(
            job_id, remote_url, drive_path, start_time, end_time, config
        ), daemon=True).start()

        return jsonify({"success": True, "job_id": job_id, "engine": "📁 Cloud Drive"})

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

def cloud_drive_status_controller(job_id):
    if job_id not in _drive_jobs:
        return jsonify({"success": False, "error": "Job not found"})
    job = _drive_jobs[job_id]
    return jsonify({
        "success": True,
        "status": job['status'],
        "progress": job['progress'],
        "message": job['message'],
        "keyframes": job.get('keyframes', []),
        "stats": job.get('stats', {}),
        "live_box": job.get('live_box'),
    })

def cloud_drive_cancel_controller(job_id):
    if job_id not in _drive_jobs:
        return jsonify({"success": False, "error": "Job not found"})
    job = _drive_jobs[job_id]
    job['status'] = 'cancelled'
    job['message'] = '🛑 Cancelled by user'
    colab_jid = job.get('colab_job_id')
    remote_url = job.get('remote_url')
    if colab_jid and remote_url:
        try:
            headers = {"Bypass-Tunnel-Reminder": "true", "User-Agent": "FrameRiot-Client"}
            requests.post(f"{remote_url}/api/cancel-job/{colab_jid}",
                         headers=headers, timeout=5)
            print(f"[CLOUD-DRIVE] 🛑 Cancel sent to Colab job {colab_jid}")
        except Exception:
            pass
    return jsonify({"success": True})

def cloud_drive_list_controller(data):
    try:
        remote_url = data.get('remote_url', '').strip().rstrip('/')
        if not remote_url:
            return jsonify({"success": False, "error": "No Cloud GPU URL"})

        headers = {"Bypass-Tunnel-Reminder": "true", "User-Agent": "FrameRiot-Client"}
        resp = requests.get(f"{remote_url}/api/drive-videos", headers=headers, timeout=10)
        if resp.status_code == 200:
            return jsonify(resp.json())
        return jsonify({"success": False, "error": f"HTTP {resp.status_code}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})
