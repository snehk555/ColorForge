import os
import re
import subprocess
import time
from flask import jsonify

def analyze_audio_controller(data):
    """Controller logic for analyzing audio levels"""
    try:
        video_path = data.get('video_path', '')
        interval = float(data.get('interval', 1.0))
        threshold_db = int(data.get('threshold_db', -30))
        start_time = float(data.get('start_time', 0))
        end_time = float(data.get('end_time', 0))

        if not video_path or not os.path.exists(video_path):
            return jsonify({"success": False, "error": "Video not found"})

        if end_time <= start_time:
            try:
                dur_out = subprocess.check_output([
                    'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                    '-of', 'csv=p=0', video_path
                ], universal_newlines=True).strip()
                end_time = float(dur_out)
            except Exception:
                end_time = start_time + 60

        duration = end_time - start_time
        print(f"\n  🎵 Audio Level Analysis: {os.path.basename(video_path)}")
        print(f"     Interval: {interval}s | Threshold: {threshold_db}dB | Range: {start_time:.1f}s-{end_time:.1f}s")

        scan_start = time.time()
        levels = []
        t = start_time
        
        while t < end_time:
            chunk_end = min(t + interval, end_time)
            chunk_dur = chunk_end - t
            if chunk_dur < 0.05:
                t += interval
                continue

            cmd = [
                'ffmpeg', '-y', '-hide_banner', '-loglevel', 'info',
                '-ss', str(t), '-t', str(chunk_dur),
                '-i', video_path,
                '-af', 'astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level',
                '-f', 'null', '-'
            ]

            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                _, err = proc.communicate(timeout=10)
                err_text = err.decode('utf-8', errors='replace')

                rms_matches = re.findall(r'lavfi\.astats\.Overall\.RMS_level=(-?[\d.]+)', err_text)
                if rms_matches:
                    rms_vals = [float(v) for v in rms_matches]
                    avg_db = sum(rms_vals) / len(rms_vals)
                else:
                    vol_match = re.search(r'mean_volume:\s*(-?[\d.]+)', err_text)
                    avg_db = float(vol_match.group(1)) if vol_match else -100.0

                if avg_db <= threshold_db or avg_db <= -90:
                    category = 'silence'
                elif avg_db <= -20:
                    category = 'low'
                elif avg_db <= -10:
                    category = 'normal'
                else:
                    category = 'loud'

                levels.append({
                    'time': round(t, 3), 'end_time': round(chunk_end, 3),
                    'level_db': round(avg_db, 1), 'category': category
                })
            except subprocess.TimeoutExpired:
                proc.kill()
                levels.append({'time': round(t, 3), 'end_time': round(chunk_end, 3), 'level_db': -100.0, 'category': 'silence'})
            except Exception:
                levels.append({'time': round(t, 3), 'end_time': round(chunk_end, 3), 'level_db': -100.0, 'category': 'silence'})

            t += interval

        elapsed = time.time() - scan_start
        silence_count = sum(1 for l in levels if l['category'] == 'silence')
        low_count = sum(1 for l in levels if l['category'] == 'low')
        normal_count = sum(1 for l in levels if l['category'] == 'normal')
        loud_count = sum(1 for l in levels if l['category'] == 'loud')

        print(f"  🎵 Done: {len(levels)} samples in {elapsed:.1f}s")
        print(f"     🔴 Silence: {silence_count} | 🟠 Low: {low_count} | 🟢 Normal: {normal_count} | 🔵 Loud: {loud_count}")

        return jsonify({
            "success": True, "levels": levels, "count": len(levels),
            "stats": {
                "silence": silence_count, "low": low_count,
                "normal": normal_count, "loud": loud_count,
                "total_duration": round(duration, 1)
            },
            "scan_time": round(elapsed, 1)
        })

    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})
