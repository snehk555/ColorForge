import os
import subprocess
import time
import re
from flask import jsonify

def detect_scenes_controller(data):
    """Controller logic for PySceneDetect and FFmpeg scene detection"""
    try:
        video_path = data.get('video_path')
        current_time = float(data.get('current_time', 0))
        chunk_back = float(data.get('chunk_back_sec', 60))
        chunk_fwd = float(data.get('chunk_forward_sec', 300))
        threshold = float(data.get('threshold', 27))

        if not video_path or not os.path.exists(video_path):
            return jsonify({"success": False, "error": "Video not found"})

        start_t = max(0, current_time - chunk_back)
        end_t = current_time + chunk_fwd

        scan_start = time.time()

        try:
            from scenedetect import detect, ContentDetector
            print(f"  PySceneDetect scanning [{start_t:.0f}s - {end_t:.0f}s] threshold={threshold}...")
            scene_list = detect(video_path, ContentDetector(threshold=threshold),
                                start_time=start_t, end_time=end_t)
            cuts = []
            for scene in scene_list:
                cut_time = scene[0].get_seconds()
                if cut_time > start_t + 0.1:
                    cuts.append(round(cut_time, 3))
            elapsed = time.time() - scan_start
            print(f"  ✅ PySceneDetect: {len(cuts)} cuts in {elapsed:.1f}s")
            return jsonify({"success": True, "scenes": cuts, "scan_time": round(elapsed, 1)})
        except ImportError:
            print("  ⚠️ PySceneDetect not installed, using FFmpeg fallback")
            ffmpeg_thresh = max(0.1, min(0.5, threshold / 100.0))
            cmd = [
                'ffmpeg', '-ss', str(start_t), '-i', video_path,
                '-t', str(end_t - start_t),
                '-vf', f'select=gt(scene\\,{ffmpeg_thresh}),showinfo',
                '-vsync', 'vfr', '-f', 'null', '-'
            ]
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            _, err = proc.communicate()
            err_text = err.decode('utf-8', errors='replace')
            cuts = []
            
            for match in re.finditer(r'pts_time:(\d+\.?\d*)', err_text):
                t = float(match.group(1)) + start_t
                if t > start_t + 0.1:
                    cuts.append(round(t, 3))
            elapsed = time.time() - scan_start
            return jsonify({"success": True, "scenes": cuts, "scan_time": round(elapsed, 1)})

    except Exception as e:
        print(f"  ❌ Scene detection error: {e}")
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})
