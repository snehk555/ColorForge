import os
import subprocess
import json
import math
from flask import jsonify

try:
    from services.video.output_blocks import active_output_blocks, normalize_source_keyframes
except ImportError:
    pass
try:
    from services.video.pyav_reader import open_video as _open_video, has_pyav as _has_pyav
except ImportError:
    _open_video = None
    _has_pyav = lambda: False

DYNAMIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'outputs', 'dynamic')
os.makedirs(DYNAMIC_DIR, exist_ok=True)

# Import shared encoder logic from dynamic_controller
from controllers.export.dynamic_controller import EASINGS, QUALITY_PRESETS, RESOLUTION_MAP, build_video_encoder_args, build_grading_runtime, apply_grading_to_bgr, detect_local_gpu
from controllers.export.dynamic_controller import _safe_print

def segment_cut_export_controller(data):
    import cv2
    import numpy as np

    try:
        video_path = data.get('video_path')
        segments = data.get('segments', [])
        keyframes = data.get('keyframes', [])
        player = data.get('player', {})
        aspect = float(data.get('aspect', 9/16))
        start_time = float(data.get('start_time') or 0)
        end_time = float(data.get('end_time') or 0)
        quality = data.get('quality', {})
        easing_type = data.get('easing', 'ease_out_cubic')
        encoder_mode = data.get('encoder_mode', 'auto')
        quality_overrides = data.get('quality_overrides', {})
        smooth_enabled = data.get('smooth_enabled', True)
        
        smooth_strength = float(data.get('smooth_strength', 0.85))
        jitter_enabled = data.get('jitter_enabled', False)
        jitter_deadzone = int(data.get('jitter_deadzone', 3))

        class CameraFilters:
            def __init__(self, s_en, s_str, j_en, j_dz):
                self.s_en = s_en
                self.s_str = s_str
                self.j_en = j_en
                self.j_dz = j_dz
                self.smooth_x = None
                self.smooth_y = None
                self.last_box = None

            def apply(self, box):
                if not box: return box
                if self.j_en and self.j_dz > 0:
                    if self.last_box is None:
                        self.last_box = box.copy()
                    else:
                        dx = abs(box['x'] - self.last_box['x'])
                        dy = abs(box['y'] - self.last_box['y'])
                        if dx < self.j_dz and dy < self.j_dz:
                            box = self.last_box.copy()
                        else:
                            self.last_box = box.copy()

                if self.s_en and self.s_str > 0:
                    if self.smooth_x is None:
                        self.smooth_x = box['x']
                        self.smooth_y = box['y']
                    else:
                        s = self.s_str
                        self.smooth_x = s * self.smooth_x + (1 - s) * box['x']
                        self.smooth_y = s * self.smooth_y + (1 - s) * box['y']
                        box = box.copy()
                        box['x'] = self.smooth_x
                        box['y'] = self.smooth_y
                        
                return box

        camera_filters = CameraFilters(smooth_enabled, smooth_strength, jitter_enabled, jitter_deadzone)

        if not video_path or not os.path.exists(video_path):
            return jsonify({"success": False, "error": "Video not found"})
        source_keyframes = data.get('source_keyframes') or keyframes
        try:
            keyframes = normalize_source_keyframes(source_keyframes)
            blocks = active_output_blocks(
                keyframes,
                data.get('output_blocks'),
                clip_start=start_time if end_time > start_time else None,
                clip_end=end_time if end_time > start_time else None,
            )
        except Exception:
            return jsonify({"success": False, "error": "Internal dependencies for keyframe normalization missing"})
            
        if not segments and not blocks:
            return jsonify({"success": False, "error": "No KEEP segments"})
        if not player or not player.get('w'):
            return jsonify({"success": False, "error": "Player dimensions missing"})

        qname = quality.get('quality_name', 'high')
        res_name = quality.get('resolution', '1080p')
        custom_res = quality.get('custom_resolution', '')
        
        if res_name == 'custom' and custom_res:
            try:
                parts = custom_res.lower().replace('×', 'x').split('x')
                target_w = int(parts[0])
                target_h = int(parts[1]) if len(parts) > 1 else int(round(target_w / aspect))
            except (ValueError, IndexError):
                target_w = 1080
                target_h = int(round(target_w / aspect))
        elif not res_name or res_name == 'source':
            target_w = None
            target_h = None
        else:
            target_w = RESOLUTION_MAP.get(res_name, 1080)
            target_h = int(round(target_w / aspect))
        
        if target_w:
            target_w = target_w if target_w % 2 == 0 else target_w - 1
            target_h = target_h if target_h % 2 == 0 else target_h - 1

        enc_args, enc_label, qp = build_video_encoder_args(encoder_mode, qname, quality_overrides)

        probe = subprocess.check_output([
            'ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height', '-of', 'csv=s=x:p=0', video_path
        ], universal_newlines=True).strip()
        orig_w, orig_h = map(int, probe.split('x'))
        
        if target_w is None:
            target_w = orig_w
            target_h = int(round(orig_w / aspect))
            target_w = target_w if target_w % 2 == 0 else target_w - 1
            target_h = target_h if target_h % 2 == 0 else target_h - 1
        
        sx = orig_w / player['w']
        sy = orig_h / player['h']
        base = os.path.splitext(os.path.basename(video_path))[0]
        grading_runtime = build_grading_runtime(data.get('grading'))

        ease_fn = EASINGS.get(easing_type, EASINGS['ease_out_cubic'])

        def get_crop_at_time(t):
            if not keyframes: return None
            if not smooth_enabled:
                active = None
                for kf in reversed(keyframes):
                    if kf['time'] <= t: active = kf; break
                return active['box'] if active else keyframes[0]['box']
            before_idx = -1
            for i in range(len(keyframes)):
                if keyframes[i]['time'] <= t: before_idx = i
            after_idx = before_idx + 1
            if before_idx < 0 and after_idx < len(keyframes): return keyframes[after_idx]['box']
            if before_idx >= 0 and after_idx >= len(keyframes): return keyframes[before_idx]['box']
            if before_idx < 0: return keyframes[0]['box']
            kf_before, kf_after = keyframes[before_idx], keyframes[after_idx]
            gap = kf_after['time'] - kf_before['time']
            if gap < 0.001: return kf_before['box']
            r = ease_fn(max(0.0, min(1.0, (t - kf_before['time']) / gap)))
            b1, b2 = kf_before['box'], kf_after['box']
            interp_box = {
                'x': b1['x'] + (b2['x'] - b1['x']) * r, 'y': b1['y'] + (b2['y'] - b1['y']) * r,
                'w': b1['w'] + (b2['w'] - b1['w']) * r, 'h': b1['h'] + (b2['h'] - b1['h']) * r,
            }
            return camera_filters.apply(interp_box)

        total_keep_dur = sum(
            (float(block.get('duration', 0) or 0) for block in blocks)
        ) if blocks else sum(s['end'] - s['start'] for s in segments)
        _safe_print(f"\n{'='*60}")
        _safe_print(f" SEGMENT CUT EXPORT - {len(blocks) if blocks else len(segments)} KEEP, {total_keep_dur:.1f}s")
        _safe_print(f" Encoder: {enc_label}")
        _safe_print(f"{'='*60}")

        gpu_info = detect_local_gpu()
        if _open_video is not None:
            try:
                reader = _open_video(video_path, gpu_available=gpu_info.get('has_gpu', False))
            except Exception as reader_err:
                return jsonify({"success": False, "error": f"Cannot open video: {reader_err}"})
        else:
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                return jsonify({"success": False, "error": "Cannot open video"})
            class _LegacyReader:
                def __init__(self, c): self._c = c; self.fps = c.get(cv2.CAP_PROP_FPS) or 30.0
                def read_frames_in_range(self, start, n):
                    self._c.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
                    for _ in range(n):
                        r, f = self._c.read()
                        if not r or f is None: break
                        yield f
                def release(self): self._c.release()
            reader = _LegacyReader(cap)
        fps = reader.fps

        video_only = os.path.join(DYNAMIC_DIR, f"{base}_segcut_video.mp4")
        ffmpeg_cmd = [
            'ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
            '-s', f'{target_w}x{target_h}', '-r', str(fps), '-i', 'pipe:0',
        ] + enc_args + ['-an', video_only]

        ffmpeg_proc = subprocess.Popen(
            ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )

        frame_count = 0
        if blocks:
            for block_idx, block in enumerate(blocks):
                seg_start, seg_end = float(block['source_start']), float(block['source_end'])
                seg_frames = max(1, int(round(float(block.get('duration', 0) or 0) * fps)))
                fi = 0
                for frame in reader.read_frames_in_range(seg_start, seg_frames):
                    current_time = min(seg_end, seg_start + (fi / fps))
                    box = get_crop_at_time(current_time)
                    if not box:
                        fi += 1
                        continue
                    cx, cy = max(0, int(round(box['x'] * sx))), max(0, int(round(box['y'] * sy)))
                    cw, ch = int(round(box['w'] * sx)), int(round(box['h'] * sy))
                    if cx + cw > orig_w: cw = orig_w - cx
                    if cy + ch > orig_h: ch = orig_h - cy
                    cw = max(2, cw if cw % 2 == 0 else cw - 1)
                    ch = max(2, ch if ch % 2 == 0 else ch - 1)
                    cropped = frame[cy:cy+ch, cx:cx+cw]
                    if cropped.size == 0:
                        fi += 1
                        continue
                    resized = cv2.resize(cropped, (target_w, target_h), interpolation=cv2.INTER_LANCZOS4)
                    if grading_runtime:
                        force_mask = (fi == 0)
                        resized = apply_grading_to_bgr(resized, grading_runtime, frame_count, force_mask_update=force_mask)
                    try:
                        ffmpeg_proc.stdin.write(resized.tobytes())
                    except BrokenPipeError:
                        break
                    frame_count += 1
                    fi += 1
        else:
            for seg_idx, seg in enumerate(segments):
                seg_start, seg_end = seg['start'], seg['end']
                seg_frames = int((seg_end - seg_start) * fps) + 1
                fi = 0
                for frame in reader.read_frames_in_range(seg_start, seg_frames):
                    current_time = seg_start + (fi / fps)
                    if current_time > seg_end + 0.05: break
                    box = get_crop_at_time(current_time)
                    if not box:
                        fi += 1
                        continue
                    cx, cy = max(0, int(round(box['x'] * sx))), max(0, int(round(box['y'] * sy)))
                    cw, ch = int(round(box['w'] * sx)), int(round(box['h'] * sy))
                    if cx + cw > orig_w: cw = orig_w - cx
                    if cy + ch > orig_h: ch = orig_h - cy
                    cw = max(2, cw if cw % 2 == 0 else cw - 1)
                    ch = max(2, ch if ch % 2 == 0 else ch - 1)
                    cropped = frame[cy:cy+ch, cx:cx+cw]
                    if cropped.size == 0:
                        fi += 1
                        continue
                    resized = cv2.resize(cropped, (target_w, target_h), interpolation=cv2.INTER_LANCZOS4)
                    if grading_runtime:
                        force_mask = (fi == 0)
                        resized = apply_grading_to_bgr(resized, grading_runtime, frame_count, force_mask_update=force_mask)
                    try: ffmpeg_proc.stdin.write(resized.tobytes())
                    except BrokenPipeError: break
                    frame_count += 1
                    fi += 1

        reader.release()
        ffmpeg_proc.stdin.close()
        _, ffmpeg_stderr = ffmpeg_proc.communicate(timeout=120)
        if ffmpeg_proc.returncode not in (0, None):
            err_tail = (ffmpeg_stderr or b'').decode('utf-8', errors='replace')[-400:]
            return jsonify({"success": False, "error": f"Video encoder failed: {err_tail or 'ffmpeg pipe error'}"})

        audio_parts = []
        audio_source_segments = blocks if blocks else segments
        for i, seg in enumerate(audio_source_segments):
            seg_audio = os.path.join(DYNAMIC_DIR, f"{base}_segcut_audio_{i}.wav")
            seg_start = seg.get('source_start', seg.get('start'))
            seg_end = seg.get('source_end', seg.get('end'))
            seg_dur = max(0.01, float(seg.get('duration', seg_end - seg_start) or 0))
            if seg.get('audio_enabled', True) is False:
                subprocess.run([
                    'ffmpeg', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                    '-t', str(seg_dur),
                    '-c:a', 'pcm_s16le',
                    '-ar', '48000', '-ac', '2', seg_audio
                ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            else:
                subprocess.run([
                    'ffmpeg', '-y', '-ss', str(seg_start), '-i', video_path,
                    '-t', str(seg_dur), '-vn',
                    '-af', 'aresample=async=1:first_pts=0',
                    '-c:a', 'pcm_s16le',
                    '-ar', '48000', '-ac', '2', seg_audio
                ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if os.path.exists(seg_audio): audio_parts.append(seg_audio)

        final_audio = os.path.join(DYNAMIC_DIR, f"{base}_segcut_audio_all.aac")
        if len(audio_parts) == 1:
            subprocess.run(['ffmpeg', '-y', '-i', audio_parts[0], '-c:a', qp.get('audio_codec', 'aac'), '-b:a', qp.get('audio_bitrate', '192k'), '-af', 'aresample=async=1:first_pts=0', final_audio], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        elif len(audio_parts) > 1:
            concat_list = os.path.join(DYNAMIC_DIR, f"{base}_segcut_audiolist.txt")
            with open(concat_list, 'w') as f:
                for ap in audio_parts: f.write(f"file '{ap}'\n")
            subprocess.run([
                'ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', concat_list,
                '-c:a', 'aac', '-b:a', qp['audio_bitrate'],
                '-af', 'aresample=async=1:first_pts=0', final_audio
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try: os.remove(concat_list)
            except: pass

        final_out = os.path.join(DYNAMIC_DIR, f"{base}_segcut.mp4")
        if os.path.exists(final_audio) and os.path.exists(video_only):
            subprocess.run([
                'ffmpeg', '-y', '-i', video_only, '-i', final_audio,
                '-c:v', 'copy', '-c:a', 'copy',
                '-movflags', '+faststart', '-shortest', final_out
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        elif os.path.exists(video_only):
            os.replace(video_only, final_out)

        for f in audio_parts + [video_only, final_audio]:
            try:
                if f and os.path.exists(f): os.remove(f)
            except: pass

        if os.path.exists(final_out) and os.path.getsize(final_out) > 0:
            mb = os.path.getsize(final_out) / (1024 * 1024)
            return jsonify({
                "success": True, "output_path": os.path.abspath(final_out),
                "size_mb": round(mb, 1), "output_duration": round(total_keep_dur, 1),
                "segments_kept": len(blocks) if blocks else len(segments), "frames": frame_count,
                "encoder_label": enc_label
            })
        return jsonify({"success": False, "error": "Output file not created or is empty"})

    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})
    finally:
        try:
            if 'reader' in locals() and reader is not None:
                reader.release()
        except Exception:
            pass
        try:
            if 'ffmpeg_proc' in locals() and ffmpeg_proc is not None:
                if ffmpeg_proc.stdin and not ffmpeg_proc.stdin.closed:
                    ffmpeg_proc.stdin.close()
                ffmpeg_proc.kill()
        except Exception:
            pass
