import os
import base64
import subprocess
import shutil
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

_gpu_info_cache = None

def _safe_print(*parts):
    text = ' '.join(str(part) for part in parts)
    try:
        print(text)
    except UnicodeEncodeError:
        sanitized = text.encode('ascii', errors='replace').decode('ascii')
        print(sanitized)

def detect_local_gpu():
    global _gpu_info_cache
    if _gpu_info_cache is not None:
        return _gpu_info_cache
    info = {'has_gpu': False, 'gpu_name': None, 'h264_nvenc': False, 'hevc_nvenc': False}
    if shutil.which('nvidia-smi'):
        try:
            r = subprocess.run(['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'],
                               capture_output=True, text=True, timeout=5)
            if r.returncode == 0 and r.stdout.strip():
                info['has_gpu'] = True
                info['gpu_name'] = r.stdout.strip().split('\n')[0]
        except Exception:
            pass
    if shutil.which('ffmpeg'):
        try:
            r = subprocess.run(['ffmpeg', '-hide_banner', '-encoders'],
                               capture_output=True, text=True, timeout=5)
            output = r.stdout + r.stderr
            info['h264_nvenc'] = 'h264_nvenc' in output
            info['hevc_nvenc'] = 'hevc_nvenc' in output
        except Exception:
            pass
    if not info['has_gpu']:
        info['h264_nvenc'] = False
        info['hevc_nvenc'] = False
    _gpu_info_cache = info
    _safe_print(f"  [GPU] Detected: {info}")
    return info


QUALITY_PRESETS = {
    "low": {"crf": 28, "preset": "fast", "audio_codec": "aac", "audio_bitrate": "128k"},
    "medium": {"crf": 23, "preset": "medium", "audio_codec": "aac", "audio_bitrate": "192k"},
    "high": {"crf": 18, "preset": "slow", "audio_codec": "aac", "audio_bitrate": "256k"},
    "ultra": {"crf": 10, "preset": "slower", "audio_codec": "aac", "audio_bitrate": "320k"},
}

NVENC_PRESETS = {
    "low":    {"qp": 30, "bitrate": "8M",  "nvenc_preset": "p4", "audio_codec": "aac", "audio_bitrate": "128k"},
    "medium": {"qp": 24, "bitrate": "15M", "nvenc_preset": "p5", "audio_codec": "aac", "audio_bitrate": "192k"},
    "high":   {"qp": 20, "bitrate": "30M", "nvenc_preset": "p6", "audio_codec": "aac", "audio_bitrate": "256k"},
    "ultra":  {"qp": 15, "bitrate": "60M", "nvenc_preset": "p7", "audio_codec": "aac", "audio_bitrate": "320k"},
}

RESOLUTION_MAP = {"720p": 720, "1080p": 1080, "1440p": 1440, "4k": 2160, "8k": 4320}

def build_video_encoder_args(encoder_mode, qname, quality_overrides=None):
    gpu = detect_local_gpu()
    overrides = quality_overrides or {}
    codec_pref = overrides.get('codec', 'h264')

    fallback_label = ''
    if encoder_mode == 'auto':
        if gpu.get('has_gpu') and codec_pref == 'h265' and gpu.get('hevc_nvenc'):
            actual = 'nvenc_hevc'
        elif gpu.get('has_gpu') and gpu.get('h264_nvenc'):
            actual = 'nvenc_h264'
        else:
            actual = 'cpu'
            fallback_label = ' (GPU unavailable, using CPU)'
    elif encoder_mode == 'gpu_h264':
        if gpu.get('has_gpu') and gpu.get('h264_nvenc'):
            actual = 'nvenc_h264'
        else:
            actual = 'cpu'
            fallback_label = ' (GPU H.264 unavailable, fallback to CPU)'
    elif encoder_mode == 'gpu_hevc':
        if gpu.get('has_gpu') and gpu.get('hevc_nvenc'):
            actual = 'nvenc_hevc'
        else:
            actual = 'cpu'
            fallback_label = ' (GPU HEVC unavailable, fallback to CPU)'
    else:
        actual = 'cpu'

    if actual.startswith('nvenc'):
        np = NVENC_PRESETS.get(qname, NVENC_PRESETS['high'])
        codec = 'h264_nvenc' if actual == 'nvenc_h264' else 'hevc_nvenc'
        qp = int(overrides.get('custom_qp', np['qp']))
        bitrate = overrides.get('custom_bitrate', np['bitrate'])
        nvenc_preset = np['nvenc_preset']
        pix_fmt = overrides.get('pix_fmt', 'yuv420p')

        args = [
            '-c:v', codec,
            '-preset', nvenc_preset,
            '-rc', 'vbr',
            '-cq', str(qp),
            '-b:v', bitrate,
            '-maxrate', str(int(bitrate.replace('M', '')) * 2) + 'M',
            '-bufsize', str(int(bitrate.replace('M', '')) * 4) + 'M',
            '-spatial_aq', '1',
            '-aq-strength', '8',
            '-rc-lookahead', '32',
            '-multipass', 'fullres',
            '-pix_fmt', pix_fmt,
            '-g', '30', '-bf', '2',
            '-movflags', '+faststart',
        ]
        gpu_name = gpu.get('gpu_name', 'NVIDIA')
        label = f"⚡ {codec.upper()} ({gpu_name}) QP={qp} BR={bitrate}"
        return args, label + fallback_label, np
    else:
        cp = QUALITY_PRESETS.get(qname, QUALITY_PRESETS['high'])
        crf = int(overrides.get('custom_crf', cp['crf']))
        preset = overrides.get('custom_preset', cp['preset'])
        pix_fmt = overrides.get('pix_fmt', 'yuv420p')

        args = [
            '-c:v', 'libx264',
            '-preset', preset,
            '-crf', str(crf),
            '-pix_fmt', pix_fmt,
            '-g', '30', '-bf', '2',
            '-movflags', '+faststart',
        ]
        label = f"💻 libx264 CRF={crf} preset={preset}"
        return args, label + fallback_label, cp

def _parse_class_ids(raw_value):
    if raw_value in (None, '', []):
        return [0]
    if isinstance(raw_value, (list, tuple, set)):
        parsed = []
        for value in raw_value:
            try:
                parsed.append(int(value))
            except Exception:
                pass
        return parsed or [0]
    if isinstance(raw_value, str):
        tokens = raw_value.replace('|', ',').replace(' ', ',').split(',')
        parsed = []
        for token in tokens:
            token = token.strip()
            if not token:
                continue
            try:
                parsed.append(int(token))
            except Exception:
                pass
        return parsed or [0]
    try:
        return [int(raw_value)]
    except Exception:
        return [0]

def _params_have_adjustments(params):
    if not isinstance(params, dict):
        return False
    for value in params.values():
        if isinstance(value, bool):
            continue
        if isinstance(value, dict) and _params_have_adjustments(value):
            return True
        if isinstance(value, (list, tuple)):
            for item in value:
                if isinstance(item, dict) and _params_have_adjustments(item):
                    return True
                if isinstance(item, (int, float)) and abs(float(item)) > 1e-9:
                    return True
        if isinstance(value, (int, float)) and abs(float(value)) > 1e-9:
            return True
        if isinstance(value, str) and value.strip():
            return True
    return False

def _decode_static_mask(mask_b64):
    if not mask_b64:
        return None
    try:
        import cv2
        import numpy as np
        mask_bytes = base64.b64decode(mask_b64)
        mask_arr = np.frombuffer(mask_bytes, dtype=np.uint8)
        mask_img = cv2.imdecode(mask_arr, cv2.IMREAD_GRAYSCALE)
        if mask_img is None:
            return None
        return mask_img.astype(np.float32) / 255.0
    except Exception as mask_err:
        _safe_print(f"  [GRADING] Static mask decode failed: {mask_err}")
        return None

def build_grading_runtime(grading):
    grading = grading or {}
    if not grading or not grading.get('enabled'):
        return None
    try:
        from services.grading.core.grade_pipeline import apply_grading_pipeline
    except ImportError:
        apply_grading_pipeline = None

    curves = grading.get('curves') or None
    fg_params = {**(grading.get('fg_params') or {})}
    bg_params = {**(grading.get('bg_params') or {})}
    global_params = {**(grading.get('global_params') or {})}
    if curves is not None:
        fg_params['curves'] = curves
        global_params['curves'] = curves

    static_mask = _decode_static_mask(grading.get('mask'))
    masked_layers_needed = (
        static_mask is not None
        or _params_have_adjustments(fg_params)
        or _params_have_adjustments(bg_params)
    )
    dynamic_mask_mode = grading.get('mask_mode') if masked_layers_needed and grading.get('mask_mode') in ('yolo', 'sam3', 'hybrid') else None

    runtime = {
        'apply_grading_pipeline': apply_grading_pipeline,
        'fg_params': fg_params,
        'bg_params': bg_params,
        'global_params': global_params,
        'static_mask': static_mask,
        'last_mask': static_mask,
        'masked_layers_needed': masked_layers_needed,
        'dynamic_mask_mode': dynamic_mask_mode,
        'mask_interval': 5,
        'yolo_model': grading.get('yolo_model', 'nano-seg'),
        'class_ids': _parse_class_ids(grading.get('class_filter')),
        'conf_threshold': 0.35,
        'sam3_text_prompt': grading.get('sam3_text_prompt') or 'person',
    }

    if dynamic_mask_mode == 'yolo':
        try:
            from services.ai.masking.yolo_segmenter import run_yolo_segmentation
            runtime['run_yolo_segmentation'] = run_yolo_segmentation
        except ImportError:
            pass
    elif dynamic_mask_mode == 'sam3':
        try:
            from services.ai.masking.sam3_segmenter import run_sam3_segmentation
            runtime['run_sam3_segmentation'] = run_sam3_segmentation
        except ImportError:
            pass
    elif dynamic_mask_mode == 'hybrid':
        try:
            from services.ai.masking.hybrid_masker import run_hybrid_mask
            runtime['run_hybrid_mask'] = run_hybrid_mask
        except ImportError:
            pass

    _safe_print(f"  [GRADING] enabled mode={dynamic_mask_mode or 'global/static'} masked_layers={masked_layers_needed}")
    return runtime

def _build_dynamic_mask(frame_bgr, runtime):
    import numpy as np
    mode = runtime.get('dynamic_mask_mode')
    if mode == 'yolo':
        result = runtime['run_yolo_segmentation'](
            frame_bgr,
            model_name=runtime['yolo_model'],
            class_ids=runtime['class_ids'],
            conf_threshold=runtime['conf_threshold'],
        )
        h, w = frame_bgr.shape[:2]
        merged = np.zeros((h, w), dtype=np.float32)
        for det in result.get('detections', []):
            det_mask = det.get('mask')
            if det_mask is None:
                continue
            merged = np.maximum(merged, det_mask.astype(np.float32) / 255.0)
        return merged
    if mode == 'sam3':
        result = runtime['run_sam3_segmentation'](
            frame_bgr,
            prompts={'text': runtime['sam3_text_prompt']},
        )
        best_mask = result.get('best_mask')
        if best_mask is None:
            return None
        return best_mask.astype(np.float32) / 255.0
    if mode == 'hybrid':
        result = runtime['run_hybrid_mask'](
            frame_bgr,
            yolo_config={
                'model_name': runtime['yolo_model'],
                'class_ids': runtime['class_ids'],
                'conf_threshold': runtime['conf_threshold'],
            },
            sam3_config={'model_name': 'sam3-base'},
        )
        combined = result.get('combined_mask')
        if combined is None:
            return None
        return combined.astype(np.float32)
    return None

def apply_grading_to_bgr(frame_bgr, grading_runtime, output_frame_index, force_mask_update=False):
    if not grading_runtime:
        return frame_bgr
    import cv2
    mask = None
    if grading_runtime.get('masked_layers_needed'):
        is_interval = (output_frame_index % max(1, grading_runtime.get('mask_interval', 5)) == 0)
        has_no_mask = grading_runtime.get('last_mask') is None
        if grading_runtime.get('dynamic_mask_mode') and (force_mask_update or is_interval or has_no_mask):
            try:
                next_mask = _build_dynamic_mask(frame_bgr, grading_runtime)
                if next_mask is not None:
                    grading_runtime['last_mask'] = next_mask
            except Exception as mask_err:
                _safe_print(f"  [GRADING] Dynamic mask failed on frame {output_frame_index}: {mask_err}")
        mask = grading_runtime.get('last_mask')
        if mask is None:
            mask = grading_runtime.get('static_mask')

    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    graded_rgb = grading_runtime['apply_grading_pipeline'](
        frame_rgb,
        mask,
        grading_runtime['fg_params'],
        grading_runtime['bg_params'],
        grading_runtime['global_params'],
    )
    return cv2.cvtColor(graded_rgb, cv2.COLOR_RGB2BGR)

def _bounce_out(t):
    n1, d1 = 7.5625, 2.75
    if t < 1/d1: return n1*t*t
    elif t < 2/d1: t -= 1.5/d1; return n1*t*t + 0.75
    elif t < 2.5/d1: t -= 2.25/d1; return n1*t*t + 0.9375
    else: t -= 2.625/d1; return n1*t*t + 0.984375

EASINGS = {
    'linear': lambda t: t,
    'ease_in_quad': lambda t: t*t,
    'ease_out_quad': lambda t: t*(2-t),
    'ease_in_out_quad': lambda t: 2*t*t if t < 0.5 else 1-(-2*t+2)**2/2,
    'ease_in_cubic': lambda t: t**3,
    'ease_out_cubic': lambda t: 1-(1-t)**3,
    'ease_in_out_cubic': lambda t: 4*t**3 if t < 0.5 else 1-(-2*t+2)**3/2,
    'ease_in_quart': lambda t: t**4,
    'ease_out_quart': lambda t: 1-(1-t)**4,
    'ease_in_out_quart': lambda t: 8*t**4 if t < 0.5 else 1-(-2*t+2)**4/2,
    'ease_in_quint': lambda t: t**5,
    'ease_out_quint': lambda t: 1-(1-t)**5,
    'ease_in_out_quint': lambda t: 16*t**5 if t < 0.5 else 1-(-2*t+2)**5/2,
    'ease_in_sine': lambda t: 1-math.cos(t*math.pi/2),
    'ease_out_sine': lambda t: math.sin(t*math.pi/2),
    'ease_in_out_sine': lambda t: -(math.cos(math.pi*t)-1)/2,
    'ease_in_expo': lambda t: 0 if t == 0 else 2**(10*t-10),
    'ease_out_expo': lambda t: 1.0 if t == 1 else 1-2**(-10*t),
    'ease_in_out_expo': lambda t: 0 if t == 0 else (1 if t == 1 else (2**(20*t-10)/2 if t < 0.5 else (2-2**(-20*t+10))/2)),
    'ease_in_circ': lambda t: 1-math.sqrt(1-t*t),
    'ease_out_circ': lambda t: math.sqrt(1-(t-1)**2),
    'ease_in_out_circ': lambda t: (1-math.sqrt(1-(2*t)**2))/2 if t < 0.5 else (math.sqrt(1-(-2*t+2)**2)+1)/2,
    'ease_in_elastic': lambda t: t if t in (0,1) else -2**(10*t-10)*math.sin((t*10-10.75)*2*math.pi/3),
    'ease_out_elastic': lambda t: t if t in (0,1) else 2**(-10*t)*math.sin((t*10-0.75)*2*math.pi/3)+1,
    'ease_in_out_elastic': lambda t: t if t in (0,1) else (-(2**(20*t-10)*math.sin((20*t-11.125)*2*math.pi/4.5))/2 if t < 0.5 else (2**(-20*t+10)*math.sin((20*t-11.125)*2*math.pi/4.5))/2+1),
    'ease_in_back': lambda t: 2.70158*t**3-1.70158*t**2,
    'ease_out_back': lambda t: 1+2.70158*(t-1)**3+1.70158*(t-1)**2,
    'ease_in_out_back': lambda t: ((2*t)**2*(3.5949095*2*t-2.5949095))/2 if t < 0.5 else ((2*t-2)**2*(3.5949095*(2*t-2)+2.5949095)+2)/2,
    'ease_out_bounce': _bounce_out,
    'ease_in_bounce': lambda t: 1-_bounce_out(1-t),
    'ease_in_out_bounce': lambda t: (1-_bounce_out(1-2*t))/2 if t < 0.5 else (1+_bounce_out(2*t-1))/2,
}

def dynamic_export_controller(data):
    import cv2
    import numpy as np

    try:
        video_path = data.get('video_path')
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
        zoom = float(data.get('zoom', 1.0))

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
        if not keyframes:
            return jsonify({"success": False, "error": "No keyframes provided"})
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
            
        if not blocks:
            return jsonify({"success": False, "error": "No output blocks to render"})
        grading_runtime = build_grading_runtime(data.get('grading'))
        ease_fn = EASINGS.get(easing_type, EASINGS['ease_out_cubic'])

        def get_crop_at_time(t):
            if not keyframes:
                return None
            if not smooth_enabled:
                active = None
                for kf in reversed(keyframes):
                    if kf['time'] <= t:
                        active = kf; break
                return active['box'] if active else keyframes[0]['box']

            before_idx = -1
            for i in range(len(keyframes)):
                if keyframes[i]['time'] <= t:
                    before_idx = i
            after_idx = before_idx + 1
            if before_idx < 0 and after_idx < len(keyframes):
                return keyframes[after_idx]['box']
            if before_idx >= 0 and after_idx >= len(keyframes):
                return keyframes[before_idx]['box']
            if before_idx < 0:
                return keyframes[0]['box']
            kf_before = keyframes[before_idx]
            kf_after = keyframes[after_idx]
            gap = kf_after['time'] - kf_before['time']
            if gap < 0.001:
                return kf_before['box']
            raw_ratio = max(0.0, min(1.0, (t - kf_before['time']) / gap))
            r = ease_fn(raw_ratio)
            b1, b2 = kf_before['box'], kf_after['box']
            interp_box = {
                'x': b1['x'] + (b2['x'] - b1['x']) * r,
                'y': b1['y'] + (b2['y'] - b1['y']) * r,
                'w': b1['w'] + (b2['w'] - b1['w']) * r,
                'h': b1['h'] + (b2['h'] - b1['h']) * r,
            }
            return camera_filters.apply(interp_box)

        _safe_print(f"\n{'='*60}")
        _safe_print(f" DYNAMIC EXPORT V2 - {len(keyframes)} KF, {len(blocks)} blocks")
        _safe_print(f" Encoder: {enc_label}")
        _safe_print(f" Smooth: {smooth_enabled}, Easing: {easing_type}, Zoom: {zoom:.1f}x")
        _safe_print(f" Resolution: {target_w}x{target_h} ({res_name})")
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

        audio_parts = []
        total_duration = sum(float(block.get('duration', 0) or 0) for block in blocks)
        for block_idx, block in enumerate(blocks):
            seg_audio = os.path.join(DYNAMIC_DIR, f"{base}_dyn_audio_{block_idx}.wav")
            block_dur = max(0.01, float(block.get('duration', 0) or 0))
            if block.get('audio_enabled', True) is False:
                subprocess.run([
                    'ffmpeg', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                    '-t', str(block_dur),
                    '-c:a', 'pcm_s16le',
                    '-ar', '48000', '-ac', '2', seg_audio
                ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            else:
                subprocess.run([
                    'ffmpeg', '-y', '-ss', str(block['source_start']), '-i', video_path,
                    '-t', str(block_dur), '-vn',
                    '-af', 'aresample=async=1:first_pts=0',
                    '-c:a', 'pcm_s16le',
                    '-ar', '48000', '-ac', '2', seg_audio
                ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if os.path.exists(seg_audio):
                audio_parts.append(seg_audio)

        audio_path = os.path.join(DYNAMIC_DIR, f"{base}_dyn_audio.aac")
        if len(audio_parts) == 1:
            subprocess.run(['ffmpeg', '-y', '-i', audio_parts[0], '-c:a', qp.get('audio_codec', 'aac'), '-b:a', qp.get('audio_bitrate', '192k'), '-af', 'aresample=async=1:first_pts=0', audio_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        elif len(audio_parts) > 1:
            concat_list = os.path.join(DYNAMIC_DIR, f"{base}_dyn_audiolist.txt")
            with open(concat_list, 'w', encoding='utf-8') as f:
                for part in audio_parts:
                    f.write(f"file '{part}'\n")
            subprocess.run([
                'ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', concat_list,
                '-c:a', 'aac', '-b:a', qp['audio_bitrate'],
                '-af', 'aresample=async=1:first_pts=0', audio_path
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                os.remove(concat_list)
            except Exception:
                pass

        video_only = os.path.join(DYNAMIC_DIR, f"{base}_dyn_video.mp4")
        ffmpeg_cmd = [
            'ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
            '-s', f'{target_w}x{target_h}', '-r', str(fps), '-i', 'pipe:0',
        ] + enc_args + ['-an', video_only]

        ffmpeg_proc = subprocess.Popen(
            ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )

        frame_count = 0
        total_frames = sum(max(1, int(round(float(block.get('duration', 0) or 0) * fps))) for block in blocks)

        for block_idx, block in enumerate(blocks):
            block_start = float(block['source_start'])
            block_end = float(block['source_end'])
            block_frames = max(1, int(round(float(block.get('duration', 0) or 0) * fps)))
            fi = 0
            for frame in reader.read_frames_in_range(block_start, block_frames):
                current_time = min(block_end, block_start + (fi / fps))
                box = get_crop_at_time(current_time)
                if not box:
                    frame_count += 1
                    fi += 1
                    continue
                cx = max(0, int(round(box['x'] * sx)))
                cy = max(0, int(round(box['y'] * sy)))
                cw = int(round(box['w'] * sx))
                ch = int(round(box['h'] * sy))
                if cx + cw > orig_w: cw = orig_w - cx
                if cy + ch > orig_h: ch = orig_h - cy
                cw = max(2, cw if cw % 2 == 0 else cw - 1)
                ch = max(2, ch if ch % 2 == 0 else ch - 1)
                if zoom > 1.0:
                    crop_cx = cx + cw / 2
                    crop_cy = cy + ch / 2
                    cw = int(round(cw / zoom))
                    ch = int(round(ch / zoom))
                    cx = int(round(crop_cx - cw / 2))
                    cy = int(round(crop_cy - ch / 2))
                    cx = max(0, cx)
                    cy = max(0, cy)
                    if cx + cw > orig_w: cx = orig_w - cw
                    if cy + ch > orig_h: cy = orig_h - ch
                    cw = max(2, cw if cw % 2 == 0 else cw - 1)
                    ch = max(2, ch if ch % 2 == 0 else ch - 1)
                cropped = frame[cy:cy+ch, cx:cx+cw]
                if cropped.size == 0:
                    frame_count += 1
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
                if frame_count % 100 == 0:
                    _safe_print(f"  Frame {frame_count}/{total_frames} block={block_idx + 1}/{len(blocks)} src={current_time:.2f}s")

        reader.release()
        ffmpeg_proc.stdin.close()
        _, ffmpeg_stderr = ffmpeg_proc.communicate(timeout=60)
        _safe_print(f"  Video pipe done - {frame_count} frames")
        if ffmpeg_proc.returncode not in (0, None):
            err_tail = (ffmpeg_stderr or b'').decode('utf-8', errors='replace')[-400:]
            return jsonify({"success": False, "error": f"Video encoder failed: {err_tail or 'ffmpeg pipe error'}"})

        final_out = os.path.join(DYNAMIC_DIR, f"{base}_dynamic.mp4")
        if os.path.exists(audio_path) and os.path.exists(video_only):
            subprocess.run([
                'ffmpeg', '-y', '-i', video_only, '-i', audio_path,
                '-c:v', 'copy', '-c:a', 'copy',
                '-movflags', '+faststart', '-shortest', final_out
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try: os.remove(video_only)
            except: pass
            try: os.remove(audio_path)
            except: pass
        elif os.path.exists(video_only):
            os.replace(video_only, final_out)
        for audio_part in audio_parts:
            try:
                if os.path.exists(audio_part):
                    os.remove(audio_part)
            except Exception:
                pass

        if os.path.exists(final_out) and os.path.getsize(final_out) > 0:
            mb = os.path.getsize(final_out) / (1024 * 1024)
            _safe_print(f"  Dynamic export -> {final_out} ({mb:.1f}MB, {frame_count} frames, {total_duration:.2f}s)")
            return jsonify({"success": True, "output_path": os.path.abspath(final_out), "size_mb": round(mb, 1), "encoder_label": enc_label})
        else:
            return jsonify({"success": False, "error": "Output file not created or is empty"})

    except Exception as e:
        _safe_print(f"  DYNAMIC EXPORT ERROR: {e}")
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
