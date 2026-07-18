"""
═══════════════════════════════════════════════════════
Dynamic Reframe — Flask Backend
All DynamicMode routes integrated.
═══════════════════════════════════════════════════════
"""
import os
import sys
import subprocess
import shutil

# Fix Windows cp1252 console crash on emoji print
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# ── AUTO-DEPENDENCY CHECK & INSTALL ──
def _auto_install_deps():
    """Check all required packages; auto-install if any are missing."""
    required = {
        'flask': 'flask',
        'flask_cors': 'flask-cors',
        'flask_socketio': 'flask-socketio',
        'cv2': 'opencv-python',
        'numpy': 'numpy',
        'scenedetect': 'scenedetect',
        'PIL': 'Pillow',
    }
    missing = []
    for module, pip_name in required.items():
        try:
            __import__(module)
        except ImportError:
            missing.append(pip_name)

    if missing:
        print(f"  [AUTO-INSTALL] Missing packages: {', '.join(missing)}")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install'] + missing)
        print(f"  [AUTO-INSTALL] Done!")
    else:
        print("  [DEPS] All Python packages OK")

    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        print("  [WARNING] FFmpeg/FFprobe NOT in PATH! Video processing will fail.")
    else:
        print("  [DEPS] FFmpeg/FFprobe OK")

_auto_install_deps()

from flask import Flask, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO
import webbrowser
from threading import Timer

FLASK_HOST = '127.0.0.1'
FLASK_PORT = 5050
CORS_ORIGINS = ['*']

app = Flask(__name__, static_folder='../frontend/dist', static_url_path='/')
CORS(app, origins=CORS_ORIGINS)
socketio = SocketIO(app, cors_allowed_origins='*', async_mode='threading')

# Route for React frontend
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_react(path):
    if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
        return app.send_static_file(path)
    elif os.path.exists(os.path.join(app.static_folder, 'index.html')):
        return app.send_static_file('index.html')
    return "React build (dist folder) not found. Run 'npm run build' in frontend directory.", 404

# ── Output directories ──
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "outputs")
DYNAMIC_DIR = os.path.join(OUTPUT_DIR, "dynamic")
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(DYNAMIC_DIR, exist_ok=True)

# ── Register ALL route Blueprints ──
from routes import ALL_BLUEPRINTS
for bp in ALL_BLUEPRINTS:
    app.register_blueprint(bp)


# ── Tracker Status & Model endpoints ──
@app.route('/api/tracker-status', methods=['GET'])
def tracker_status():
    try:
        from services.ai.ai_tracker import _model_manager, get_available_models
        return jsonify({
            "success": True,
            "available": True,
            "device": _model_manager.device,
            "models": get_available_models(),
        })
    except ImportError as e:
        return jsonify({"success": False, "error": str(e)})


@app.route('/api/v5-easings', methods=['GET'])
def v5_easings():
    easings = [
        "linear",
        "ease_in_quad", "ease_out_quad", "ease_in_out_quad",
        "ease_in_cubic", "ease_out_cubic", "ease_in_out_cubic",
        "ease_in_quart", "ease_out_quart", "ease_in_out_quart",
        "ease_in_quint", "ease_out_quint", "ease_in_out_quint",
        "ease_in_sine", "ease_out_sine", "ease_in_out_sine",
        "ease_in_expo", "ease_out_expo", "ease_in_out_expo",
        "ease_in_circ", "ease_out_circ", "ease_in_out_circ",
        "ease_in_elastic", "ease_out_elastic", "ease_in_out_elastic",
        "ease_in_back", "ease_out_back", "ease_in_out_back",
        "ease_in_bounce", "ease_out_bounce", "ease_in_out_bounce",
    ]
    return jsonify({"success": True, "easings": easings, "count": len(easings)})


@app.route('/api/track-models', methods=['GET'])
def track_models():
    try:
        from services.ai.ai_tracker import get_available_models
        return jsonify({"success": True, "models": get_available_models()})
    except ImportError:
        return jsonify({"success": True, "models": [
            {"name": "nano-seg", "desc": "Fastest + Masks", "available": True}
        ]})


@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'app': 'DynamicReframe'})


# ── WebSocket Auto-Shutdown System ──
_connected_clients = set()
_shutdown_timer = None
_SHUTDOWN_DELAY = 10  # seconds grace period for refresh

@socketio.on('connect')
def _ws_connect():
    global _shutdown_timer
    from flask import request
    sid = request.sid
    _connected_clients.add(sid)
    # Cancel any pending shutdown
    if _shutdown_timer is not None:
        _shutdown_timer.cancel()
        _shutdown_timer = None
    print(f"  \U0001f517 Client connected (sid={sid[:8]}..., total={len(_connected_clients)})")

@socketio.on('disconnect')
def _ws_disconnect():
    global _shutdown_timer
    from flask import request
    sid = request.sid
    _connected_clients.discard(sid)
    print(f"  \u274c Client disconnected (sid={sid[:8]}..., remaining={len(_connected_clients)})")
    # If no clients remain, start shutdown countdown
    if len(_connected_clients) == 0:
        print(f"  \u23f3 No clients left. Server will shut down in {_SHUTDOWN_DELAY}s unless a client reconnects...")
        _shutdown_timer = Timer(_SHUTDOWN_DELAY, _do_shutdown)
        _shutdown_timer.daemon = True
        _shutdown_timer.start()

@socketio.on('ws-ping')
def _ws_ping():
    return 'pong'

def _do_shutdown():
    print(f"\n{'='*60}")
    print(f"  \U0001f4a4 No clients reconnected. Shutting down server...")
    print(f"  \u2705 Cleaning up UI and background processes...")
    try:
        # Kill NodeJS frontend process
        os.system("taskkill /F /IM node.exe /T >nul 2>&1")
        # Kill the specific CMD windows we spawned in start.bat
        os.system('taskkill /F /FI "WINDOWTITLE eq ColorForge_Frontend" /IM cmd.exe /T >nul 2>&1')
        os.system('taskkill /F /FI "WINDOWTITLE eq ColorForge_Backend" /IM cmd.exe /T >nul 2>&1')
    except Exception as e:
        print(f"  [Warning] Cleanup error: {e}")
    print(f"  \u2705 RAM freed. Goodbye!")
    print(f"{'='*60}\n")
    os._exit(0)


def open_browser():
    webbrowser.open_new(f'http://{FLASK_HOST}:{FLASK_PORT}/')


if __name__ == '__main__':
    print(f"\n{'='*60}")
    print(f"  Dynamic Reframe \u2014 FrameRiot")
    print(f"{'='*60}")
    print(f"  Output: {os.path.abspath(DYNAMIC_DIR)}")
    print(f"  Routes: {len(ALL_BLUEPRINTS)} blueprints")
    print(f"  Server: http://{FLASK_HOST}:{FLASK_PORT}")
    print(f"  Auto-Shutdown: {_SHUTDOWN_DELAY}s after last client disconnects")
    print(f"{'='*60}\n")
    # Timer(1.5, open_browser).start() # Disabled: Vite handles browser launch
    socketio.run(app, host=FLASK_HOST, port=FLASK_PORT, debug=True, allow_unsafe_werkzeug=True)
