import os
import subprocess
import json
from flask import jsonify, Response

def pick_file_controller():
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        path = filedialog.askopenfilename(
            title="Select Input Video",
            filetypes=[("Video Files", "*.mp4;*.mov;*.avi;*.mkv;*.webm;*.ts"), ("All Files", "*.*")]
        )
        root.destroy()
        return jsonify({"path": path if path else ""})
    except Exception as e:
        return jsonify({"path": "", "error": str(e)})


def stream_video_controller(path, range_header):
    if not path or not os.path.exists(path):
        return "File not found", 404
    
    ext = os.path.splitext(path)[1].lower()
    mime_map = {
        '.mp4': 'video/mp4', '.webm': 'video/webm', '.mkv': 'video/x-matroska',
        '.avi': 'video/x-msvideo', '.mov': 'video/quicktime', '.ts': 'video/mp2t'
    }
    mime = mime_map.get(ext, 'video/mp4')
    file_size = os.path.getsize(path)
    
    if range_header:
        byte_start = 0
        byte_end = file_size - 1
        range_match = range_header.replace('bytes=', '').split('-')
        byte_start = int(range_match[0]) if range_match[0] else 0
        byte_end = int(range_match[1]) if range_match[1] else file_size - 1
        content_length = byte_end - byte_start + 1

        def gen_range():
            with open(path, 'rb') as f:
                f.seek(byte_start)
                rem = content_length
                while rem > 0:
                    d = f.read(min(524288, rem))
                    if not d:
                        break
                    rem -= len(d)
                    yield d

        resp = Response(gen_range(), status=206, mimetype=mime)
        resp.headers['Content-Range'] = f'bytes {byte_start}-{byte_end}/{file_size}'
        resp.headers['Content-Length'] = content_length
        resp.headers['Accept-Ranges'] = 'bytes'
        resp.headers['Access-Control-Allow-Origin'] = '*'
        return resp
    else:
        def gen():
            with open(path, 'rb') as f:
                while True:
                    d = f.read(524288)
                    if not d:
                        break
                    yield d

        resp = Response(gen(), mimetype=mime)
        resp.headers['Content-Length'] = file_size
        resp.headers['Accept-Ranges'] = 'bytes'
        resp.headers['Access-Control-Allow-Origin'] = '*'
        return resp


def video_fps_controller(data):
    try:
        video_path = data.get('video_path')
        if not video_path or not os.path.exists(video_path):
            return jsonify({"fps": 30})
        probe = subprocess.check_output([
            'ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=r_frame_rate',
            '-of', 'csv=s=x:p=0', video_path
        ], universal_newlines=True).strip()
        parts = probe.split('/')
        if len(parts) == 2:
            fps = round(float(parts[0]) / float(parts[1]), 3)
        else:
            fps = float(probe)
        print(f"  FPS detected: {fps}")
        return jsonify({"fps": fps})
    except Exception as e:
        print(f"  FPS detection error: {e}")
        return jsonify({"fps": 30})


def video_info_controller(path):
    if not path or not os.path.exists(path):
        return jsonify({"error": "File not found"}), 404
    try:
        cmd = [
            'ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height,r_frame_rate,duration',
            '-show_entries', 'format=duration',
            '-of', 'json', path
        ]
        output = subprocess.check_output(cmd, universal_newlines=True)
        data = json.loads(output)
        stream = data.get('streams', [{}])[0]
        fmt = data.get('format', {})
        w = int(stream.get('width', 0))
        h = int(stream.get('height', 0))
        dur = float(stream.get('duration', 0) or fmt.get('duration', 0) or 0)
        fps_str = stream.get('r_frame_rate', '30/1')
        try:
            num, den = fps_str.split('/')
            fps = round(float(num) / float(den), 2)
        except:
            fps = 30.0
        print(f"  Video Info: {w}x{h}, {dur:.1f}s, {fps}fps")
        return jsonify({"width": w, "height": h, "duration": dur, "fps": fps})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
