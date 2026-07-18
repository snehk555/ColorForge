"""
═══════════════════════════════════════════════════════════════
FRAMERIOTE — COLAB GPU SHELL v4
═══════════════════════════════════════════════════════════════
Paste this entire script into a Google Colab cell and run it.
It will:
  1. Install dependencies (ultralytics, flask, localtunnel)
  2. Mount Google Drive (for Drive mode)
  3. Start Flask server with endpoints:
     - /api/upload-tracker   → Receive ai_tracker.py from PC (auto)
     - /api/track-video      → Receive uploaded video (fast!)
     - /api/track-drive-video→ Process from Drive path (fastest!)
     - /api/track-frame      → Frame-by-frame (slow fallback)
  4. Start localtunnel for public URL
  5. Print URL → paste into FrameRiot UI

KEY: All tracking logic comes from ai_tracker.py uploaded by PC.
     ZERO duplicate code — always in sync with local!
═══════════════════════════════════════════════════════════════
"""

import subprocess, sys, os, time, threading, uuid, json, gc, shutil

# ═══════════════════════════════════════
# 1. ENVIRONMENT SETUP
# ═══════════════════════════════════════
def setup_environment():
    print("🔧 Setting up AI Environment (Checking dependencies)...")
    print("📦 Installing required Python packages (Flask, Ultralytics)...")
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q',
        '--upgrade', 'ultralytics', 'flask', 'flask-cors', 'requests'])

    # Download cloudflared binary for tunnel
    print("📦 Downloading cloudflared binary...")
    CF_URL = 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64'
    CF_PATH = '/usr/local/bin/cloudflared'
    if not os.path.exists(CF_PATH):
        subprocess.run(['wget', '-q', '-O', CF_PATH, CF_URL], check=True)
        subprocess.run(['chmod', '+x', CF_PATH], check=True)
    print("✅ cloudflared ready.")

    # Verify ultralytics version
    import ultralytics
    ver = ultralytics.__version__
    print(f"📦 Ultralytics version: {ver}")
    # Pre-download the default YOLO26 nano-seg model
    try:
        from ultralytics import YOLO
        print("📥 Pre-downloading YOLO26 nano-seg model...")
        model_test = YOLO('yolo26n-seg.pt')
        print(f"✅ YOLO26-Seg model loaded: {model_test.ckpt_path if hasattr(model_test, 'ckpt_path') else 'yolo26n-seg.pt'}")
        del model_test
        gc.collect()
    except Exception as e:
        print(f"⚠️ YOLO26 download failed: {e}")
        print("   Make sure ultralytics is latest: pip install --upgrade ultralytics")

setup_environment()

# ═══════════════════════════════════════
# 2. GOOGLE DRIVE (lazy mount — only when user picks Drive mode)
# ═══════════════════════════════════════
DRIVE_MOUNTED = False
DRIVE_VIDEO_DIR = '/content/drive/MyDrive/FrameRiot_Videos'

def mount_drive():
    """Mount Google Drive on demand. Returns True if mounted successfully."""
    global DRIVE_MOUNTED
    if DRIVE_MOUNTED:
        return True
    try:
        from google.colab import drive
        print("\n📁 Mounting Google Drive (user requested Drive mode)...")
        drive.mount('/content/drive', force_remount=False)
        os.makedirs(DRIVE_VIDEO_DIR, exist_ok=True)
        DRIVE_MOUNTED = True
        print(f"✅ Google Drive mounted. Upload videos to: {DRIVE_VIDEO_DIR}")
        return True
    except Exception as e:
        print(f"❌ Drive mount failed: {e}")
        return False

print("📁 Google Drive: will mount on demand when you select Drive mode")

# ═══════════════════════════════════════
# 3. IMPORTS & GLOBALS
# ═══════════════════════════════════════
import cv2
import numpy as np
import torch
import base64
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# GPU Detection
DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
if DEVICE == 'cuda':
    gpu_name = torch.cuda.get_device_name(0)
    print(f"🎮 GPU detected: {gpu_name}")
else:
    print("⚠️ No GPU — running on CPU (will be slower)")

# Model Registry (must match ai_tracker.py)
MODEL_REGISTRY = {
    'nano-seg':   'yolo26n-seg.pt',
    'small-seg':  'yolo26s-seg.pt',
    'medium-seg': 'yolo26m-seg.pt',
    'large-seg':  'yolo26l-seg.pt',
    'nano':       'yolo26n.pt',
    'small':      'yolo26s.pt',
}

# Loaded models cache
_models = {}
_jobs = {}  # Track video processing jobs

def get_model(model_name):
    """Load or return cached YOLO26 model. No fallback — only YOLO26-Seg series."""
    if model_name in _models:
        return _models[model_name]

    from ultralytics import YOLO
    model_file = MODEL_REGISTRY.get(model_name, 'yolo26n-seg.pt')

    print(f"\n🔄 Model Requested by Phone/PC: {model_name}")
    print(f"📥 Downloading/Loading '{model_file}' onto {DEVICE.upper()}...")

    model = YOLO(model_file)
    model.to(DEVICE)

    actual_name = os.path.basename(model.ckpt_path) if hasattr(model, 'ckpt_path') else model_file
    print(f"✅ Model {model_name} ready on: {DEVICE.upper()} (file: {actual_name})")
    _models[model_name] = model
    return model


# ── SAM3 Model with Drive Caching ──
_sam3_model = None
DRIVE_MODEL_DIR = '/content/drive/MyDrive/FrameRiot_Models'

def get_sam3_model():
    """Load SAM3 model with Google Drive caching.
    First checks Drive for cached sam3.pt, then downloads if missing.
    Model persists across Colab sessions via Drive.
    """
    global _sam3_model
    if _sam3_model is not None:
        return _sam3_model

    from ultralytics import SAM
    import hashlib

    # Try Drive cache first (persists across sessions)
    drive_path = os.path.join(DRIVE_MODEL_DIR, 'sam3.pt')
    if DRIVE_MOUNTED and os.path.exists(drive_path):
        file_size = os.path.getsize(drive_path)
        if file_size > 100_000_000:  # >100MB = valid model file
            print(f'[SAM3] 📂 Loading SAM3 from Drive cache: {drive_path} ({file_size/1024/1024:.0f}MB)')
            _sam3_model = SAM(drive_path)
            _sam3_model.to(DEVICE)
            print(f'[SAM3] ✅ SAM3 loaded from Drive on {DEVICE.upper()}')
            return _sam3_model
        else:
            print(f'[SAM3] ⚠️ Drive file too small ({file_size}B), re-downloading...')

    # Download fresh
    print(f'[SAM3] 📥 Downloading SAM3 (~3.4GB). This may take 3-5 minutes...')
    _sam3_model = SAM('sam3.pt')
    _sam3_model.to(DEVICE)
    print(f'[SAM3] ✅ SAM3 downloaded and loaded on {DEVICE.upper()}')

    # Cache to Drive for future sessions
    if DRIVE_MOUNTED:
        try:
            os.makedirs(DRIVE_MODEL_DIR, exist_ok=True)
            # Find the downloaded file (ultralytics saves it in cwd or ~/.cache)
            import shutil
            downloaded_path = None
            # Check common locations
            for candidate in [
                os.path.join(os.getcwd(), 'sam3.pt'),
                os.path.join(os.path.expanduser('~'), '.cache', 'ultralytics', 'sam3.pt'),
                'sam3.pt',
            ]:
                if os.path.exists(candidate) and os.path.getsize(candidate) > 100_000_000:
                    downloaded_path = candidate
                    break
            # Also check model's own path
            if downloaded_path is None and hasattr(_sam3_model, 'ckpt_path'):
                ckpt = str(_sam3_model.ckpt_path)
                if os.path.exists(ckpt):
                    downloaded_path = ckpt

            if downloaded_path and os.path.abspath(downloaded_path) != os.path.abspath(drive_path):
                shutil.copy2(downloaded_path, drive_path)
                print(f'[SAM3] 💾 Cached SAM3 to Drive: {drive_path} ({os.path.getsize(drive_path)/1024/1024:.0f}MB)')
                print(f'[SAM3] 🔄 Next session will load from Drive instantly (no re-download!)')
            else:
                print(f'[SAM3] ⚠️ Could not find downloaded file to cache to Drive')
        except Exception as cache_err:
            print(f'[SAM3] ⚠️ Drive caching failed: {cache_err} (model still works in memory)')

    return _sam3_model


# ═══════════════════════════════════════
# 4. AI TRACKER MODULE (received from PC)
# ═══════════════════════════════════════
_tracker_module = None   # Will hold imported ai_tracker module
_tracker_version = None  # Hash of uploaded file for change detection

def _get_tracker_module():
    """Get the imported ai_tracker module. Returns None if not uploaded yet."""
    return _tracker_module

def _import_tracker(file_path='/content/ai_tracker.py'):
    """from services.ai import ai_tracker.py dynamically."""
    global _tracker_module
    import importlib.util
    spec = importlib.util.spec_from_file_location("ai_tracker_colab", file_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _tracker_module = mod
    print(f"[COLAB] ✅ ai_tracker module imported successfully")
    # List available classes
    classes = [c for c in dir(mod) if not c.startswith('_')]
    print(f"[COLAB]    Classes: {', '.join(classes[:15])}...")
    return mod


# ═══════════════════════════════════════
# 5. VIDEO PROCESSING ENGINE (uses ai_tracker.py classes)
# ═══════════════════════════════════════
def process_video(video_path, config, job_id):
    """Process entire video on GPU using ai_tracker.py classes from PC."""
    try:
        mod = _get_tracker_module()
        if mod is None:
            _jobs[job_id]['status'] = 'error'
            _jobs[job_id]['message'] = 'ai_tracker.py not uploaded yet! Enable Cloud GPU and try again.'
            return

        model_name = config.get('model_name', 'nano-seg')
        class_ids = config.get('class_ids', [0])
        conf = float(config.get('person_confidence', config.get('conf', 0.35)))
        detect_interval = int(config.get('detect_interval', 5))
        kf_interval_sec = float(config.get('keyframe_interval_sec', 1.0))
        start_time = float(config.get('start_time', 0))
        end_time = float(config.get('end_time', 0))
        init_bbox = config.get('init_bbox', None)
        player_size = config.get('player_size', {'w': 640, 'h': 360})
        aspect_lock = bool(config.get('aspect_lock', True))
        scene_cut_threshold = float(config.get('scene_cut_threshold', 50.0))

        _jobs[job_id]['status'] = 'loading'
        _jobs[job_id]['message'] = f'Loading {model_name}...'

        model = get_model(model_name)

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            _jobs[job_id]['status'] = 'error'
            _jobs[job_id]['message'] = f'Cannot open video: {video_path}'
            return

        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames_in_video = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        vid_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        vid_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        scale_x = vid_w / player_size['w']
        scale_y = vid_h / player_size['h']

        if start_time > 0:
            cap.set(cv2.CAP_PROP_POS_MSEC, start_time * 1000)
        if end_time <= start_time:
            end_time = total_frames_in_video / fps

        total_duration = end_time - start_time
        max_frames = int(total_duration * fps) + 1

        # Init bbox in video coordinates
        init_bbox_vid = None
        if init_bbox:
            init_bbox_vid = (
                int(init_bbox['x'] * scale_x),
                int(init_bbox['y'] * scale_y),
                int((init_bbox['x'] + init_bbox['w']) * scale_x),
                int((init_bbox['y'] + init_bbox['h']) * scale_y),
            )

        # ═══ CREATE TRACKER FROM ai_tracker.py ═══
        # Use the EXACT same AISubjectTracker class from PC!
        # IMPORTANT: Disable remote mode since WE ARE the GPU server!
        config['use_remote'] = False
        config['remote_url'] = ''
        # CLOUD FIX: Disable auto-pause — user can't fix box remotely,
        # so keep tracking and try to re-detect instead of stopping
        config['auto_pause_threshold'] = 999999
        tracker = mod.AISubjectTracker(config=config, model_name=model_name)
        tracker.crop_box_size = (int(init_bbox['w']), int(init_bbox['h'])) if init_bbox else None
        tracker._player_w = int(player_size['w'])
        tracker._player_h = int(player_size['h'])

        # Override model manager to use our cached models
        # (ai_tracker.py's ModelManager looks for local files — we use Colab's get_model)
        class ColabModelManager:
            def __init__(self):
                self._device = DEVICE
            def get_model(self, name='nano-seg'):
                return get_model(name)
            @property
            def device(self):
                return self._device
            @property
            def is_seg(self):
                return '-seg' in model_name
        mod._model_manager = ColabModelManager()

        keyframes = []
        last_kf_time = -999

        _jobs[job_id]['status'] = 'tracking'
        _jobs[job_id]['message'] = f'🎯 Tracking with {model_name} on {DEVICE.upper()}...'
        t_start = time.time()

        for frame_idx in range(max_frames):
            if _jobs[job_id].get('cancel', False):
                _jobs[job_id]['status'] = 'cancelled'
                _jobs[job_id]['message'] = f'Cancelled — {len(keyframes)} KF saved'
                break

            ret, frame = cap.read()
            if not ret:
                break

            current_time = start_time + (frame_idx / fps)
            if current_time > end_time + 0.05:
                break

            # ═══ USE ai_tracker.py's process_frame() ═══
            use_init = init_bbox_vid if frame_idx < 3 else None
            result = tracker.process_frame(
                frame, current_time, scale_x, scale_y, init_bbox_vid=use_init)

            if result:
                box_canvas = result['box']

                # Generate keyframe at intervals
                if current_time - last_kf_time >= kf_interval_sec:
                    keyframes.append({
                        'time': round(float(current_time), 3),
                        'box': box_canvas,
                        'confidence': round(float(result['confidence']), 2),
                        'source': result['source'],
                    })
                    last_kf_time = current_time

                # Live box for ghost overlay (same format as local ai_tracker.py)
                _jobs[job_id]['live_box'] = {
                    'box': box_canvas,
                    'confidence': result['confidence'],
                    'source': result['source'],
                    'state': result['state'],
                }

            # Cloud: no auto-pause — if target lost, just keep going
            # (tracker will try to re-detect on next detect frame)

            # Update progress
            elapsed = time.time() - t_start
            progress = min(99, int((frame_idx / max(1, max_frames)) * 100))
            current_fps = (frame_idx + 1) / max(0.1, elapsed)
            _jobs[job_id]['progress'] = progress
            _jobs[job_id]['keyframes'] = keyframes

            if result and result.get('source') == 'fallback':
                state_tag = '📌'
            elif hasattr(mod, 'TrackerState') and tracker.state == mod.TrackerState.PREDICT_ONLY:
                state_tag = '⚠️'
            else:
                state_tag = '🎯'
            _jobs[job_id]['message'] = (
                f'{state_tag} {model_name} | {current_time:.1f}s / {end_time:.1f}s | '
                f'{len(keyframes)} KF | {DEVICE.upper()} | {current_fps:.0f}fps'
            )
            _jobs[job_id]['stats'] = _build_stats(tracker, frame_idx + 1, model_name, len(keyframes), elapsed)

        cap.release()

        # Final stats
        elapsed = time.time() - t_start
        _jobs[job_id]['status'] = 'done'
        _jobs[job_id]['progress'] = 100
        _jobs[job_id]['message'] = f'✅ Done — {len(keyframes)} keyframes in {elapsed:.1f}s'
        _jobs[job_id]['keyframes'] = keyframes
        _jobs[job_id]['stats'] = _build_stats(tracker, max_frames, model_name, len(keyframes), elapsed)
        print(f"[COLAB] ✅ Job {job_id} done — {len(keyframes)} KF in {elapsed:.1f}s")

    except Exception as e:
        import traceback; traceback.print_exc()
        _jobs[job_id]['status'] = 'error'
        _jobs[job_id]['message'] = f'Error: {str(e)}'


def _build_stats(tracker, frame_count, model_name, keyframes_count, elapsed_time=1.0):
    """Build stats dict for job result."""
    actual_time = max(0.1, elapsed_time)
    ai_calls = getattr(tracker, 'ai_calls', 0)
    return {
        'total_frames': frame_count,
        'ai_calls': ai_calls,
        'ai_percentage': round((ai_calls / max(1, frame_count)) * 100, 1),
        'total_keyframes': keyframes_count,
        'model': model_name,
        'device': DEVICE.upper(),
        'time_taken': round(actual_time, 2),
        'fps': round(frame_count / actual_time, 1),
    }


# ═══════════════════════════════════════
# 6. FLASK ENDPOINTS
# ═══════════════════════════════════════

@app.route('/')
def index():
    return jsonify({
        "status": "ready",
        "device": DEVICE,
        "gpu_name": torch.cuda.get_device_name(0) if DEVICE == 'cuda' else 'CPU',
        "drive_mounted": DRIVE_MOUNTED,
        "drive_video_dir": DRIVE_VIDEO_DIR if DRIVE_MOUNTED else None,
        "models": list(MODEL_REGISTRY.keys()),
        "active_jobs": len([j for j in _jobs.values() if j['status'] == 'tracking']),
        "tracker_loaded": _tracker_module is not None,
    })


# ─── UPLOAD AI TRACKER FROM PC ───
@app.route('/api/upload-tracker', methods=['POST'])
def upload_tracker():
    """Receive ai_tracker.py from PC and import it."""
    global _tracker_version
    try:
        code = request.data.decode('utf-8')
        if not code or len(code) < 100:
            return jsonify({"success": False, "error": "Empty or too small file"})

        # Check if same version already loaded
        import hashlib
        new_hash = hashlib.md5(code.encode()).hexdigest()[:12]
        if new_hash == _tracker_version and _tracker_module is not None:
            return jsonify({"success": True, "message": "Same version already loaded", "hash": new_hash})

        # Save to /content/
        save_path = '/content/ai_tracker.py'
        with open(save_path, 'w', encoding='utf-8') as f:
            f.write(code)

        file_size = len(code) / 1024
        print(f"\n[COLAB] 📥 Received ai_tracker.py ({file_size:.1f}KB)")

        # Import the module
        _import_tracker(save_path)
        _tracker_version = new_hash

        return jsonify({
            "success": True,
            "message": f"ai_tracker.py loaded ({file_size:.1f}KB)",
            "hash": new_hash,
            "device": DEVICE,
        })

    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})


# ─── BUTTON 1: RECEIVE UPLOADED VIDEO ───
@app.route('/api/track-video', methods=['POST'])
def track_video_upload():
    """Receive uploaded video file, process in background, return job ID."""
    try:
        if 'video' not in request.files:
            return jsonify({"success": False, "error": "No video file in request"})

        if _tracker_module is None:
            return jsonify({"success": False, "error": "ai_tracker.py not uploaded yet! PC should auto-upload."})

        video_file = request.files['video']
        config_json = request.form.get('config', '{}')
        config = json.loads(config_json)

        # Save uploaded video to temp
        job_id = str(uuid.uuid4())[:8]
        temp_dir = f'/tmp/frameriort_{job_id}'
        os.makedirs(temp_dir, exist_ok=True)
        video_path = os.path.join(temp_dir, 'input.mp4')
        video_file.save(video_path)

        file_size = os.path.getsize(video_path) / (1024 * 1024)
        print(f"\n[COLAB] 📥 Received video: {file_size:.1f}MB → {video_path}")

        _jobs[job_id] = {
            'status': 'queued', 'progress': 0,
            'message': 'Video received, starting...',
            'keyframes': [], 'stats': {}, 'cancel': False,
            'temp_dir': temp_dir,
        }

        config['start_time'] = config.get('start_time', 0)
        config['end_time'] = config.get('end_time', 0)
        t = threading.Thread(target=process_video, args=(video_path, config, job_id), daemon=True)
        t.start()

        return jsonify({"success": True, "job_id": job_id, "engine": f"YOLO26-Seg ({DEVICE.upper()})"})

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


# ─── BUTTON 3: GOOGLE DRIVE PATH ───
@app.route('/api/track-drive-video', methods=['POST'])
def track_drive_video():
    """Process video directly from Google Drive path."""
    try:
        data = request.json
        drive_path = data.get('drive_path', '')
        config = data.get('config', {})

        if _tracker_module is None:
            return jsonify({"success": False, "error": "ai_tracker.py not uploaded yet!"})

        if not DRIVE_MOUNTED:
            if not mount_drive():
                return jsonify({"success": False, "error": "Google Drive mount failed."})

        if not drive_path.startswith('/'):
            drive_path = os.path.join(DRIVE_VIDEO_DIR, drive_path)

        if not os.path.exists(drive_path):
            available = []
            if os.path.exists(DRIVE_VIDEO_DIR):
                available = [f for f in os.listdir(DRIVE_VIDEO_DIR)
                           if f.lower().endswith(('.mp4', '.mov', '.avi', '.mkv', '.webm'))]
            return jsonify({
                "success": False,
                "error": f"Video not found: {drive_path}",
                "available_videos": available,
                "drive_dir": DRIVE_VIDEO_DIR,
            })

        job_id = str(uuid.uuid4())[:8]
        file_size = os.path.getsize(drive_path) / (1024 * 1024)
        print(f"\n[COLAB] 📁 Drive video: {drive_path} ({file_size:.1f}MB)")

        _jobs[job_id] = {
            'status': 'queued', 'progress': 0,
            'message': 'Starting Drive video processing...',
            'keyframes': [], 'stats': {}, 'cancel': False,
        }

        config['start_time'] = config.get('start_time', 0)
        config['end_time'] = config.get('end_time', 0)
        t = threading.Thread(target=process_video, args=(drive_path, config, job_id), daemon=True)
        t.start()

        return jsonify({"success": True, "job_id": job_id, "engine": f"YOLO26-Seg ({DEVICE.upper()})"})

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


# ─── BUTTON 2: FRAME-BY-FRAME (kept for fallback) ───
@app.route('/api/track-frame', methods=['POST'])
def track_frame():
    """Single frame detection (slow fallback mode)."""
    try:
        data = request.json
        b64_img = data.get('image')
        class_ids = data.get('class_ids', [0])
        conf = float(data.get('conf', 0.35))
        model_name = data.get('model_name', 'nano-seg')

        img_bytes = base64.b64decode(b64_img)
        nparr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if frame is None:
            return jsonify({"success": False, "error": "Cannot decode image"})

        model = get_model(model_name)
        results = model(frame, conf=conf, classes=class_ids if class_ids else None,
                       verbose=False, device=DEVICE)
        result = results[0]

        if len(result.boxes) == 0:
            return jsonify({"success": True, "box": None, "confidence": 0})

        best_i = 0; best_area = 0
        for i, box in enumerate(result.boxes):
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
            area = (x2-x1) * (y2-y1)
            if area > best_area:
                best_area = area; best_i = i

        box = result.boxes[best_i]
        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().tolist()
        return jsonify({
            "success": True,
            "box": [x1, y1, x2-x1, y2-y1],
            "confidence": float(box.conf[0]),
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


# ═══════════════════════════════════════
# 6B. GPU EXPORT ENDPOINTS
# ═══════════════════════════════════════
_exporter_module = None
_exporter_version = None
_export_jobs = {}

@app.route('/api/upload-exporter', methods=['POST'])
def upload_exporter():
    """Receive colab_exporter.py from PC and import it."""
    global _exporter_module, _exporter_version
    try:
        code = request.data.decode('utf-8')
        if not code or len(code) < 100:
            return jsonify({"success": False, "error": "Empty or too small file"})
        import hashlib
        new_hash = hashlib.md5(code.encode()).hexdigest()[:12]
        if new_hash == _exporter_version and _exporter_module is not None:
            return jsonify({"success": True, "message": "Same version already loaded", "hash": new_hash})
        save_path = '/content/colab_exporter.py'
        with open(save_path, 'w', encoding='utf-8') as f:
            f.write(code)
        file_size = len(code) / 1024
        print(f"\n[COLAB] 📥 Received colab_exporter.py ({file_size:.1f}KB)")
        import importlib.util
        spec = importlib.util.spec_from_file_location("colab_exporter", save_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _exporter_module = mod
        _exporter_version = new_hash
        print(f"[COLAB] ✅ colab_exporter module imported successfully")
        return jsonify({"success": True, "message": f"colab_exporter.py loaded ({file_size:.1f}KB)", "hash": new_hash, "device": DEVICE})
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})


@app.route('/api/start-export', methods=['POST'])
def start_export():
    """Start GPU export job — supports single, batch, and segment cut modes."""
    try:
        if _exporter_module is None:
            return jsonify({"success": False, "error": "colab_exporter.py not uploaded yet! Click Export again."})
        data = request.json
        config = data.get('config', {})
        export_type = config.get('export_type', 'single')  # 'single', 'batch', 'segment'
        video_source = config.get('video_source', 'drive')
        video_path = config.get('video_path', '')

        # If Drive source, ensure mounted
        if video_source == 'drive':
            if not DRIVE_MOUNTED:
                if not mount_drive():
                    return jsonify({"success": False, "error": "Google Drive mount failed."})
            if not video_path.startswith('/'):
                video_path = os.path.join(DRIVE_VIDEO_DIR, video_path)
        if not os.path.exists(video_path):
            return jsonify({"success": False, "error": f"Video not found: {video_path}"})

        job_id = f"ex_{str(uuid.uuid4())[:8]}"
        _export_jobs[job_id] = {
            'status': 'queued', 'progress': 0,
            'message': 'Export job queued...', 'cancel': False,
            'output': None, 'stats': {},
        }

        # Route to correct export function
        if export_type == 'batch':
            clips = config.get('clips', [])
            if not clips:
                return jsonify({"success": False, "error": "No clips provided for batch export"})
            t = threading.Thread(
                target=_exporter_module.run_batch_gpu_export,
                args=(video_path, clips, config, _export_jobs[job_id]),
                daemon=True
            )
            print(f"[COLAB] 🎬 BATCH export job {job_id} — {len(clips)} clips")
        elif export_type == 'segment':
            segments = config.get('segments', [])
            if not segments:
                return jsonify({"success": False, "error": "No segments provided for segment cut"})
            t = threading.Thread(
                target=_exporter_module.run_segment_gpu_export,
                args=(video_path, config, _export_jobs[job_id]),
                daemon=True
            )
            print(f"[COLAB] 🎬 SEGMENT CUT export job {job_id} — {len(segments)} segs")
        else:
            t = threading.Thread(
                target=_exporter_module.run_gpu_export,
                args=(video_path, config, _export_jobs[job_id]),
                daemon=True
            )
            print(f"[COLAB] 🎬 Single export job {job_id} for: {video_path}")

        t.start()
        return jsonify({"success": True, "job_id": job_id, "engine": f"GPU Export ({DEVICE.upper()})"})
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})


@app.route('/api/export-status/<job_id>', methods=['GET'])
def export_status(job_id):
    """Poll GPU export job progress."""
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


@app.route('/api/cancel-export/<job_id>', methods=['POST'])
def cancel_export(job_id):
    """Cancel a GPU export job."""
    if job_id in _export_jobs:
        _export_jobs[job_id]['cancel'] = True
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Job not found"})


# ═══════════════════════════════════════
# 6C. COLOR GRADING ENDPOINTS (remote GPU grading)
# ═══════════════════════════════════════
_grading_module = None
_grading_version = None
_grade_jobs = {}


@app.route('/api/upload-grading', methods=['POST'])
def upload_grading():
    """Receive zipped grading module from PC, extract and import."""
    global _grading_module, _grading_version
    try:
        import hashlib, zipfile, io, importlib, importlib.util
        zip_data = request.data
        if not zip_data or len(zip_data) < 100:
            return jsonify({"success": False, "error": "Empty or too small grading zip"})

        new_hash = hashlib.md5(zip_data).hexdigest()[:12]
        if new_hash == _grading_version and _grading_module is not None:
            return jsonify({"success": True, "message": "Same grading version already loaded", "hash": new_hash})

        # Extract zip to /content/grading/
        grading_dir = '/content/grading'
        if os.path.exists(grading_dir):
            import shutil
            shutil.rmtree(grading_dir)
        os.makedirs(grading_dir, exist_ok=True)

        with zipfile.ZipFile(io.BytesIO(zip_data), 'r') as zf:
            zf.extractall(grading_dir)

        file_size = len(zip_data) / 1024
        print(f"\n[COLAB] 📥 Received grading module ({file_size:.1f}KB)")

        # Import grade_pipeline from extracted module
        pipeline_path = os.path.join(grading_dir, 'grade_pipeline.py')
        if not os.path.exists(pipeline_path):
            return jsonify({"success": False, "error": "grade_pipeline.py not found in zip"})

        # Add grading dir to sys.path so relative imports work
        if grading_dir not in sys.path:
            sys.path.insert(0, grading_dir)

        # Import the package by loading __init__.py first
        init_path = os.path.join(grading_dir, '__init__.py')
        if os.path.exists(init_path):
            spec = importlib.util.spec_from_file_location('grading', init_path,
                submodule_search_locations=[grading_dir])
            grading_pkg = importlib.util.module_from_spec(spec)
            sys.modules['grading'] = grading_pkg
            spec.loader.exec_module(grading_pkg)

        # Now import grade_pipeline
        spec = importlib.util.spec_from_file_location('grading.grade_pipeline', pipeline_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _grading_module = mod
        _grading_version = new_hash

        print(f"[COLAB] ✅ grading module imported successfully")
        funcs = [f for f in dir(mod) if not f.startswith('_')]
        print(f"[COLAB]    Functions: {', '.join(funcs[:15])}")

        return jsonify({"success": True, "message": f"Grading module loaded ({file_size:.1f}KB)", "hash": new_hash, "device": DEVICE})
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})


@app.route('/api/grade-preview', methods=['POST'])
def grade_preview_colab():
    """Generate a color-graded preview of a single frame on GPU."""
    try:
        if _grading_module is None:
            return jsonify({"success": False, "error": "Grading module not uploaded yet!"})

        data = request.json
        frame_b64 = data.get('frame')
        fg_params = data.get('fg_params') or {}
        bg_params = data.get('bg_params') or {}
        global_params = data.get('global_params') or {}
        mask_b64 = data.get('mask')

        if not frame_b64:
            return jsonify({"success": False, "error": "No frame data provided"})

        # Decode frame
        frame_bytes = base64.b64decode(frame_b64)
        nparr = np.frombuffer(frame_bytes, np.uint8)
        frame_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if frame_bgr is None:
            return jsonify({"success": False, "error": "Cannot decode frame"})

        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        # Decode mask
        mask = None
        if mask_b64:
            mask_bytes = base64.b64decode(mask_b64)
            mask_arr = np.frombuffer(mask_bytes, dtype=np.uint8)
            mask_img = cv2.imdecode(mask_arr, cv2.IMREAD_GRAYSCALE)
            if mask_img is not None:
                mask = mask_img.astype(np.float32) / 255.0

        # Apply grading pipeline
        graded_rgb = _grading_module.apply_grading_pipeline(frame_rgb, mask, fg_params, bg_params, global_params)

        # RGB → BGR for encoding
        graded_bgr = cv2.cvtColor(graded_rgb, cv2.COLOR_RGB2BGR)
        _, buffer = cv2.imencode('.jpg', graded_bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])
        graded_b64 = base64.b64encode(buffer).decode('utf-8')

        return jsonify({"success": True, "graded_frame": graded_b64, "device": DEVICE})
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})


@app.route('/api/mask-frame', methods=['POST'])
def mask_frame_colab():
    """Generate segmentation mask on Colab GPU.
    Receives frame as base64, runs YOLO-seg, returns mask as base64 PNG.
    """
    try:
        data = request.json
        frame_b64 = data.get('frame')
        mode = data.get('mode', 'yolo')
        yolo_config = data.get('yolo_config') or {}
        sam3_config = data.get('sam3_config') or {}
        sam3_prompts = data.get('sam3_prompts') or {}

        if not frame_b64:
            return jsonify({"success": False, "error": "No frame data provided"})

        # Decode frame
        frame_bytes = base64.b64decode(frame_b64)
        nparr = np.frombuffer(frame_bytes, np.uint8)
        frame_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if frame_bgr is None:
            return jsonify({"success": False, "error": "Cannot decode frame"})

        h, w = frame_bgr.shape[:2]
        mask = np.zeros((h, w), dtype=np.float32)
        detections = []

        if mode in ('yolo', 'hybrid'):
            model_name = yolo_config.get('model_name', 'nano-seg')
            class_ids = yolo_config.get('class_ids', [0])
            conf_threshold = float(yolo_config.get('conf_threshold', 0.35))

            model = get_model(model_name)
            results = model(frame_bgr, conf=conf_threshold, verbose=False)

            if results and len(results) > 0:
                result = results[0]
                if hasattr(result, 'masks') and result.masks is not None:
                    mask_data = result.masks.data
                    names = result.names
                    for mi in range(mask_data.shape[0]):
                        cls_id = int(result.boxes.cls[mi].item()) if mi < len(result.boxes.cls) else -1
                        if class_ids and cls_id not in class_ids:
                            continue
                        conf = float(result.boxes.conf[mi].item()) if mi < len(result.boxes.conf) else 0.0
                        mask_np = mask_data[mi].cpu().numpy()
                        resized = cv2.resize(mask_np, (w, h), interpolation=cv2.INTER_NEAREST)
                        mask = np.maximum(mask, (resized > 0.5).astype(np.float32))
                        # Bounding box
                        x1, y1, x2, y2 = result.boxes.xyxy[mi].cpu().numpy().astype(int).tolist()
                        detections.append({
                            'box': [x1, y1, x2, y2],
                            'class_id': cls_id,
                            'class_name': names.get(cls_id, f'class_{cls_id}'),
                            'confidence': round(conf, 4),
                        })

        elif mode == 'sam3':
            # Genuine SAM3 on Colab GPU with Drive caching
            sam3_model = get_sam3_model()
            text = sam3_prompts.get('text', 'person')
            points = sam3_prompts.get('points')
            boxes = sam3_prompts.get('boxes')

            # Build SAM3 inference kwargs
            sam_kwargs = {'verbose': False}
            if text:
                sam_kwargs['texts'] = text
                results = sam3_model(frame_bgr, **sam_kwargs)
            elif points:
                sam_kwargs['points'] = [[p[0], p[1]] for p in points]
                sam_kwargs['labels'] = [int(p[2]) for p in points]
                results = sam3_model(frame_bgr, **sam_kwargs)
            elif boxes:
                sam_kwargs['bboxes'] = boxes
                results = sam3_model(frame_bgr, **sam_kwargs)
            else:
                # Default: text prompt 'person'
                sam_kwargs['texts'] = 'person'
                results = sam3_model(frame_bgr, **sam_kwargs)

            if results and len(results) > 0 and hasattr(results[0], 'masks') and results[0].masks is not None:
                mask_data = results[0].masks.data
                for mi in range(min(mask_data.shape[0], 3)):  # Top 3 masks
                    mask_np = mask_data[mi].cpu().numpy()
                    resized = cv2.resize(mask_np, (w, h), interpolation=cv2.INTER_NEAREST)
                    mask = np.maximum(mask, (resized > 0.5).astype(np.float32))

        # Encode mask as base64 PNG
        mask_uint8 = (mask * 255).astype(np.uint8)
        _, buffer = cv2.imencode('.png', mask_uint8)
        mask_b64 = base64.b64encode(buffer).decode('utf-8')

        print(f'[COLAB] ✅ Mask generated ({mode}) on {DEVICE} — {len(detections)} detections')
        return jsonify({
            'success': True,
            'mask': mask_b64,
            'mode': mode,
            'detections': detections,
            'frame_shape': [h, w],
            'device': DEVICE,
        })
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})


@app.route('/api/grade-export', methods=['POST'])
def grade_export_colab():
    """Start background graded video export on GPU."""
    try:
        if _grading_module is None:
            return jsonify({"success": False, "error": "Grading module not uploaded yet!"})

        data = request.json
        video_path = data.get('video_path', '')
        if not video_path.startswith('/'):
            video_path = os.path.join(DRIVE_VIDEO_DIR, video_path)

        if not os.path.exists(video_path):
            return jsonify({"success": False, "error": f"Video not found: {video_path}"})

        job_id = f"gr_{str(uuid.uuid4())[:8]}"
        _grade_jobs[job_id] = {
            'status': 'running', 'progress': 0, 'frames_done': 0,
            'error': None, 'output_path': None, 'cancelled': False,
        }

        t = threading.Thread(
            target=_run_grade_export_colab,
            args=(job_id, video_path, data),
            daemon=True
        )
        t.start()

        return jsonify({"success": True, "job_id": job_id, "message": f"Grading export started [{job_id}]"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route('/api/grade-status', methods=['GET'])
def grade_status_colab():
    """Poll grading export job progress."""
    job_id = request.args.get('job_id')
    if not job_id or job_id not in _grade_jobs:
        return jsonify({"success": False, "error": "Job not found"})
    job = _grade_jobs[job_id]
    return jsonify({
        "success": True, "status": job['status'],
        "progress": job['progress'], "frames_done": job['frames_done'],
        "error": job.get('error'), "output_path": job.get('output_path'),
    })


def _safe_float(val, default=0.0):
    """Safe float conversion — handles None, empty string, invalid types."""
    try:
        return float(val) if val is not None and val != '' else default
    except (ValueError, TypeError):
        return default


def _mux_audio_colab(video_only_path, original_video_path, final_output_path, start_time=0.0):
    """Mux original audio into graded video using FFmpeg on Colab."""
    if not shutil.which('ffmpeg'):
        print('[COLAB-GRADE] ⚠️ FFmpeg not found — output will be silent')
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
            try: os.remove(video_only_path)
            except OSError: pass
            return final_output_path
        else:
            err = result.stderr.decode('utf-8', errors='replace')[-200:]
            print(f'[COLAB-GRADE] ⚠️ FFmpeg mux failed: {err}')
            if video_only_path != final_output_path:
                shutil.move(video_only_path, final_output_path)
            return final_output_path
    except Exception as e:
        print(f'[COLAB-GRADE] ⚠️ Audio mux error: {e}')
        if video_only_path != final_output_path:
            try: shutil.move(video_only_path, final_output_path)
            except OSError: pass
        return final_output_path


def _run_grade_export_colab(job_id, video_path, data):
    """Background thread: process video frame-by-frame with grading on GPU + FFmpeg audio mux."""
    job = _grade_jobs[job_id]
    try:
        # ── Null-param safety ──
        start_time = max(0.0, _safe_float(data.get('start_time'), 0.0))
        end_time = _safe_float(data.get('end_time'), 0.0)
        fg_params = data.get('fg_params') or {}
        bg_params = data.get('bg_params') or {}
        global_params = data.get('global_params') or {}
        mask_b64 = data.get('mask')

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            job['error'] = 'Could not open video'
            job['status'] = 'failed'
            return

        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        # ── Dimension guard ──
        if w <= 0 or h <= 0:
            job['error'] = f'Invalid video dimensions: {w}x{h}'
            job['status'] = 'failed'
            cap.release()
            return

        # ── Temporal validation ──
        if end_time <= 0:
            end_time = total_frames / fps
        if end_time <= start_time:
            end_time = total_frames / fps

        start_frame = int(start_time * fps)
        end_frame = min(int(end_time * fps), total_frames)
        frame_count = max(1, end_frame - start_frame)

        # Output to Drive if mounted, else /tmp
        if DRIVE_MOUNTED:
            output_dir = os.path.join(DRIVE_VIDEO_DIR, '..', 'FrameRiot_Exports')
        else:
            output_dir = '/tmp/frameriort_exports'
        os.makedirs(output_dir, exist_ok=True)
        base = os.path.splitext(os.path.basename(video_path))[0]
        video_only_path = os.path.join(output_dir, f'{base}_graded_{job_id}_tmp.mp4')
        final_output_path = os.path.join(output_dir, f'{base}_graded_{job_id}.mp4')

        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        writer = cv2.VideoWriter(video_only_path, fourcc, fps, (w, h))

        if not writer.isOpened():
            job['error'] = 'Could not create output video writer'
            job['status'] = 'failed'
            cap.release()
            return

        # Decode static mask (with error handling)
        static_mask = None
        if mask_b64:
            try:
                mask_bytes = base64.b64decode(mask_b64)
                mask_arr = np.frombuffer(mask_bytes, dtype=np.uint8)
                mask_img = cv2.imdecode(mask_arr, cv2.IMREAD_GRAYSCALE)
                if mask_img is not None:
                    static_mask = mask_img.astype(np.float32) / 255.0
            except Exception as mask_err:
                print(f'[COLAB-GRADE] ⚠️ Mask decode failed: {mask_err}')

        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        processed = 0

        # ── Pre-allocate frame buffers (no per-frame malloc) ──
        rgb_buffer = np.empty((h, w, 3), dtype=np.uint8)
        bgr_buffer = np.empty((h, w, 3), dtype=np.uint8)

        # ── Dynamic mask setup: run segmenter per-frame ──
        mask_mode = data.get('mask_mode', 'static')
        mask_config = data.get('mask_config') or {}
        dynamic_mask_mode = mask_mode if mask_mode in ('yolo', 'sam3', 'hybrid') else None
        mask_interval = int(mask_config.get('mask_interval', 5))
        yolo_model_obj = None
        last_dynamic_mask = static_mask

        if dynamic_mask_mode in ('yolo', 'hybrid'):
            try:
                model_name = mask_config.get('model_name', 'nano-seg')
                yolo_model_obj = get_model(model_name)
                print(f'[COLAB-GRADE] 🎯 Dynamic masking on GPU (mode={dynamic_mask_mode}, interval={mask_interval})')
            except Exception as model_err:
                print(f'[COLAB-GRADE] ⚠️ Could not load YOLO: {model_err}, using static mask')
                dynamic_mask_mode = None

        for i in range(frame_count):
            if job.get('cancelled'):
                job['status'] = 'cancelled'
                break
            ret, frame_bgr = cap.read()
            if not ret:
                break

            # In-place color conversion
            cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB, dst=rgb_buffer)

            # ── Dynamic mask: regenerate at interval ──
            mask = static_mask
            if dynamic_mask_mode and (i % mask_interval == 0):
                try:
                    if dynamic_mask_mode in ('yolo', 'hybrid') and yolo_model_obj is not None:
                        yolo_cls = mask_config.get('class_ids', [0])
                        yolo_conf = float(mask_config.get('conf_threshold', 0.35))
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
                        sam3_prompts = mask_config.get('sam3_prompts', {})
                        if not sam3_prompts:
                            sam3_prompts = {'text': mask_config.get('text_prompt', 'person')}
                        # Genuine SAM3 on Colab GPU with Drive caching
                        sam3_model = get_sam3_model()
                        text = sam3_prompts.get('text', 'person')
                        sam_kwargs = {'verbose': False}
                        if sam3_prompts.get('points'):
                            pts = sam3_prompts['points']
                            sam_kwargs['points'] = [[p[0], p[1]] for p in pts]
                            sam_kwargs['labels'] = [int(p[2]) for p in pts]
                        elif sam3_prompts.get('boxes'):
                            sam_kwargs['bboxes'] = sam3_prompts['boxes']
                        elif text:
                            sam_kwargs['texts'] = text
                        else:
                            sam_kwargs['texts'] = 'person'
                        sam_results = sam3_model(frame_bgr, **sam_kwargs)
                        new_mask = np.zeros((h, w), dtype=np.float32)
                        if sam_results and len(sam_results) > 0 and hasattr(sam_results[0], 'masks') and sam_results[0].masks is not None:
                            mask_data = sam_results[0].masks.data
                            for mi in range(min(mask_data.shape[0], 3)):
                                mask_np = mask_data[mi].cpu().numpy()
                                resized = cv2.resize(mask_np, (w, h), interpolation=cv2.INTER_NEAREST)
                                new_mask = np.maximum(new_mask, (resized > 0.5).astype(np.float32))
                        last_dynamic_mask = new_mask
                        mask = last_dynamic_mask

                except Exception as seg_err:
                    print(f'[COLAB-GRADE] ⚠️ Dynamic mask frame {i} error: {seg_err}')
                    mask = last_dynamic_mask
            elif dynamic_mask_mode:
                mask = last_dynamic_mask

            graded_rgb = _grading_module.apply_grading_pipeline(rgb_buffer, mask, fg_params, bg_params, global_params)
            cv2.cvtColor(graded_rgb, cv2.COLOR_RGB2BGR, dst=bgr_buffer)
            try:
                writer.write(bgr_buffer)
            except (BrokenPipeError, OSError):
                break

            processed += 1
            if processed % 10 == 0 or processed == frame_count:
                job['progress'] = round(processed / frame_count * 100, 1)
                job['frames_done'] = processed

        cap.release()
        writer.release()
        print(f'[COLAB-GRADE] \u2705 Video writing done \u2014 {processed} frames')

        if job.get('cancelled'):
            try: os.remove(video_only_path)
            except OSError: pass
            return

        # ── FFmpeg audio mux ──
        job['message'] = 'Muxing audio...'
        final_path = _mux_audio_colab(video_only_path, video_path, final_output_path, start_time)

        job['status'] = 'done'
        job['output_path'] = final_path
        job['progress'] = 100
        print(f'[COLAB-GRADE] ✅ Job {job_id} complete: {final_path}')
    except Exception as e:
        import traceback; traceback.print_exc()
        job['error'] = str(e)
        job['status'] = 'failed'


# ─── JOB STATUS POLLING ───
@app.route('/api/job-status/<job_id>', methods=['GET'])
def job_status(job_id):
    """Poll tracking job progress."""
    if job_id not in _jobs:
        return jsonify({"success": False, "error": "Job not found"})

    job = _jobs[job_id]
    return jsonify({
        "success": True,
        "status": job['status'],
        "progress": job['progress'],
        "message": job['message'],
        "keyframes": job.get('keyframes', []),
        "stats": job.get('stats', {}),
        "live_box": job.get('live_box'),
    })


# ─── CANCEL JOB ───
@app.route('/api/cancel-job/<job_id>', methods=['POST'])
def cancel_job(job_id):
    if job_id in _jobs:
        _jobs[job_id]['cancel'] = True
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Job not found"})


# ─── LIST DRIVE VIDEOS ───
@app.route('/api/drive-videos', methods=['GET'])
def list_drive_videos():
    """List video files in the Drive folder."""
    if not DRIVE_MOUNTED:
        if not mount_drive():
            return jsonify({"success": False, "error": "Drive not mounted"})
    try:
        videos = []
        for f in os.listdir(DRIVE_VIDEO_DIR):
            if f.lower().endswith(('.mp4', '.mov', '.avi', '.mkv', '.webm')):
                fp = os.path.join(DRIVE_VIDEO_DIR, f)
                videos.append({
                    'name': f,
                    'path': fp,
                    'size_mb': round(os.path.getsize(fp) / (1024*1024), 1)
                })
        return jsonify({"success": True, "videos": videos, "dir": DRIVE_VIDEO_DIR})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


# ═══════════════════════════════════════
# 7. START SERVER + CLOUDFLARE TUNNEL
# ═══════════════════════════════════════
PORT = 5100

def start_cloudflare_tunnel():
    """Start cloudflared quick tunnel (no account needed) and print URL."""
    time.sleep(3)
    try:
        proc = subprocess.Popen(
            ['cloudflared', 'tunnel', '--url', f'http://localhost:{PORT}'],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        # cloudflared prints URL on stderr
        for line in iter(proc.stderr.readline, ''):
            line = line.strip()
            if '.trycloudflare.com' in line:
                # Extract URL from log line
                import re
                match = re.search(r'(https://[\w-]+\.trycloudflare\.com)', line)
                if match:
                    url = match.group(1)
                    print(f"\n{'='*60}")
                    print(f"🌐 CLOUDFLARE PUBLIC URL: {url}")
                    print(f"{'='*60}")
                    print(f"\n📋 PASTE THIS URL into FrameRiot → Cloud GPU URL box")
                    print(f"\n📁 Google Drive Video Folder: {DRIVE_VIDEO_DIR}")
                    print(f"   Upload videos there for fastest processing!")
                    print(f"\n💡 Modes available:")
                    print(f"   ⚡ Auto Upload — PC cuts & sends video clip")
                    print(f"   📁 Google Drive — Process directly from Drive")
                    print(f"   🐢 Frame-by-Frame — Slow fallback")
                    print(f"\n🎨 NEW: Color Grading on GPU!")
                    print(f"   → Grading module auto-uploads from PC")
                    print(f"   → Preview + Export both run on Colab GPU")
                    print(f"\n🔑 ai_tracker.py auto-uploads from PC!")
                    print(f"   → ZERO code duplication, always in sync!")
                    print(f"\n{'='*60}")
                    break
    except Exception as e:
        print(f"⚠️ Cloudflare tunnel error: {e}")
        print(f"   Server still running at http://localhost:{PORT}")
        print(f"   Try: pip install cloudflared OR download from GitHub")

print(f"\n{'='*60}")
print(f"🌐 STARTING CLOUDFLARE TUNNEL...")
threading.Thread(target=start_cloudflare_tunnel, daemon=True).start()
app.run(host='0.0.0.0', port=PORT, debug=False, use_reloader=False)
