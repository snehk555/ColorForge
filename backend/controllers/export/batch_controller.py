import os
import json
import subprocess
from flask import jsonify, current_app

DYNAMIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'outputs', 'dynamic')
os.makedirs(DYNAMIC_DIR, exist_ok=True)

def batch_dynamic_export_controller(data):
    try:
        video_path = data.get('video_path')
        mode = data.get('mode', 'separate')
        quality_override = data.get('quality_override', {})

        if not video_path or not os.path.exists(video_path):
            return jsonify({"success": False, "error": "Video not found"})

        base = os.path.splitext(os.path.basename(video_path))[0]
        json_path = os.path.join(DYNAMIC_DIR, f"{base}_dynamic.json")
        if not os.path.exists(json_path):
            return jsonify({"success": False, "error": "No dynamic clips saved!"})

        with open(json_path, 'r', encoding='utf-8') as f:
            clips = json.load(f)
        if not clips:
            return jsonify({"success": False, "error": "No clips in JSON"})

        print(f"\n{'='*60}\n BATCH DYNAMIC — {mode.upper()} ({len(clips)} clips)\n{'='*60}")

        exported = []
        for clip_idx, clip in enumerate(clips):
            clip['video_path'] = video_path
            if quality_override:
                clip['quality'] = quality_override
            if 'smooth_enabled' in data:
                clip['smooth_enabled'] = data['smooth_enabled']
            if 'smooth_strength' in data:
                clip['smooth_strength'] = data['smooth_strength']
            if 'jitter_enabled' in data:
                clip['jitter_enabled'] = data['jitter_enabled']
            if 'jitter_deadzone' in data:
                clip['jitter_deadzone'] = data['jitter_deadzone']
            if 'easing' in data:
                clip['easing'] = data['easing']
            if 'grading' in data and not clip.get('grading'):
                clip['grading'] = data['grading']

            try:
                with current_app.test_request_context(
                    '/api/dynamic-export', method='POST',
                    json=clip, content_type='application/json'
                ):
                    from routes.export.route_dynamic_export import dynamic_export
                    result = dynamic_export()
                    result_data = result.get_json()
                    if result_data.get('success'):
                        cn = clip.get('clip_number', clip_idx + 1)
                        src = result_data['output_path']
                        dst = os.path.join(DYNAMIC_DIR, f"{base}_dynamic{cn:03d}.mp4")
                        try:
                            if os.path.exists(dst): os.remove(dst)
                            os.rename(src, dst)
                            exported.append(dst)
                        except Exception:
                            exported.append(src)
                    else:
                        print(f"  ⚠️ Clip {clip_idx+1} export failed: {result_data.get('error')}")
            except Exception as e:
                print(f"  ❌ Clip {clip_idx+1} export error: {e}")

        if mode == 'merge' and len(exported) > 1:
            concat_list = os.path.join(DYNAMIC_DIR, f"{base}_dyn_concat.txt")
            with open(concat_list, 'w') as f:
                for ef in exported:
                    f.write(f"file '{os.path.abspath(ef)}'\n")
            merged_out = os.path.join(DYNAMIC_DIR, f"{base}_dynamic_merged.mp4")
            proc = subprocess.Popen([
                'ffmpeg', '-y', '-f', 'concat', '-safe', '0',
                '-i', concat_list, '-c', 'copy',
                '-movflags', '+faststart', merged_out
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            proc.communicate()
            try: os.remove(concat_list)
            except: pass
            for ef in exported:
                try: os.remove(ef)
                except: pass
            if proc.returncode == 0 and os.path.exists(merged_out):
                mb = os.path.getsize(merged_out) / (1024 * 1024)
                return jsonify({"success": True, "output_path": os.path.abspath(merged_out),
                                "size_mb": round(mb, 1), "total": len(clips), "exported": len(exported)})

        return jsonify({"success": True, "total": len(clips), "exported": len(exported),
                        "files": [os.path.abspath(f) for f in exported]})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


def batch_segment_export_controller(data):
    try:
        video_path = data.get('video_path')
        mode = data.get('mode', 'separate')
        quality_override = data.get('quality_override', {})

        if not video_path or not os.path.exists(video_path):
            return jsonify({"success": False, "error": "Video not found"})

        base = os.path.splitext(os.path.basename(video_path))[0]
        json_path = os.path.join(DYNAMIC_DIR, f"{base}_segment.json")
        if not os.path.exists(json_path):
            return jsonify({"success": False, "error": "No segment clips saved!"})

        with open(json_path, 'r', encoding='utf-8') as f:
            clips = json.load(f)
        if not clips:
            return jsonify({"success": False, "error": "No clips in JSON"})

        print(f"\n{'='*60}\n BATCH SEGMENT — {mode.upper()} ({len(clips)} clips)\n{'='*60}")

        exported = []
        for clip in clips:
            clip['video_path'] = video_path
            if quality_override:
                clip['quality'] = quality_override
            if data.get('grading') and not clip.get('grading'):
                clip['grading'] = data['grading']

            if clip.get('output_blocks'):
                clip['source_keyframes'] = clip.get('source_keyframes') or clip.get('keyframes', [])
                clip['keyframes'] = clip['source_keyframes']
                with current_app.test_request_context(
                    '/api/segment-cut-export', method='POST',
                    json=clip, content_type='application/json'
                ):
                    from routes.export.route_segment_export import segment_cut_export
                    result = segment_cut_export()
                    result_data = result.get_json()
                    if result_data.get('success'):
                        cn = clip.get('clip_number', len(exported) + 1)
                        src = result_data['output_path']
                        dst = os.path.join(DYNAMIC_DIR, f"{base}_segment{cn:03d}.mp4")
                        try:
                            if os.path.exists(dst): os.remove(dst)
                            os.rename(src, dst)
                            exported.append(dst)
                        except:
                            exported.append(src)
                continue

            dynKeyframes = clip.get('keyframes', [])
            cut_removed_kfs = clip.get('cut_removed_kfs', [])
            audio_levels = clip.get('audio_levels', [])
            cut_removed_audio = clip.get('cut_removed_audio', [])

            kfSegments = []
            for i in range(len(dynKeyframes)):
                if f"kf_{i}" in cut_removed_kfs:
                    continue
                kf = dynKeyframes[i]
                nextTime = dynKeyframes[i + 1]['time'] if i + 1 < len(dynKeyframes) else kf['time'] + 0.5
                lastSeg = kfSegments[-1] if kfSegments else None
                if lastSeg and abs(lastSeg['end'] - kf['time']) < 0.05:
                    lastSeg['end'] = nextTime
                else:
                    kfSegments.append({'start': kf['time'], 'end': nextTime, 'state': 'keep'})

            segments = []
            if audio_levels:
                audioSegs = []
                segStart = segEnd = None
                for i, level in enumerate(audio_levels):
                    if f"audio_{i}" not in cut_removed_audio:
                        if segStart is None: segStart = level['time']
                        segEnd = level['end_time']
                    else:
                        if segStart is not None:
                            audioSegs.append({'start': segStart, 'end': segEnd})
                            segStart = segEnd = None
                if segStart is not None:
                    audioSegs.append({'start': segStart, 'end': segEnd})
                for kfSeg in kfSegments:
                    for audioSeg in audioSegs:
                        os_ = max(kfSeg['start'], audioSeg['start'])
                        oe = min(kfSeg['end'], audioSeg['end'])
                        if oe > os_ + 0.05:
                            segments.append({'start': os_, 'end': oe, 'state': 'keep'})
            else:
                segments = kfSegments

            if not segments:
                continue

            clip['segments'] = segments
            clip['keyframes'] = [dynKeyframes[i] for i in range(len(dynKeyframes)) if f"kf_{i}" not in cut_removed_kfs]

            with current_app.test_request_context(
                '/api/segment-cut-export', method='POST',
                json=clip, content_type='application/json'
            ):
                from routes.export.route_segment_export import segment_cut_export
                result = segment_cut_export()
                result_data = result.get_json()
                if result_data.get('success'):
                    cn = clip.get('clip_number', len(exported) + 1)
                    src = result_data['output_path']
                    dst = os.path.join(DYNAMIC_DIR, f"{base}_segment{cn:03d}.mp4")
                    try:
                        if os.path.exists(dst): os.remove(dst)
                        os.rename(src, dst)
                        exported.append(dst)
                    except:
                        exported.append(src)

        if mode == 'merge' and len(exported) > 1:
            concat_list = os.path.join(DYNAMIC_DIR, f"{base}_seg_concat.txt")
            with open(concat_list, 'w') as f:
                for ef in exported: f.write(f"file '{os.path.abspath(ef)}'\n")
            merged_out = os.path.join(DYNAMIC_DIR, f"{base}_segment_merged.mp4")
            proc = subprocess.Popen([
                'ffmpeg', '-y', '-f', 'concat', '-safe', '0',
                '-i', concat_list, '-c', 'copy',
                '-movflags', '+faststart', merged_out
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            proc.communicate()
            try: os.remove(concat_list)
            except: pass
            for ef in exported:
                try: os.remove(ef)
                except: pass
            if proc.returncode == 0 and os.path.exists(merged_out):
                mb = os.path.getsize(merged_out) / (1024 * 1024)
                return jsonify({"success": True, "output_path": os.path.abspath(merged_out),
                                "size_mb": round(mb, 1), "total": len(clips), "exported": len(exported)})

        return jsonify({"success": True, "total": len(clips), "exported": len(exported),
                        "files": [os.path.abspath(f) for f in exported]})
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})
