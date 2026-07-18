"""
═══════════════════════════════════════════════════════════════
COLAB_EXPORTER.PY — GPU Export Engine for FrameRiot
═══════════════════════════════════════════════════════════════
This file is AUTO-UPLOADED from your PC to Google Colab.
It handles: Keyframe interpolation → Crop → FFmpeg GPU encode → Drive save.
DO NOT edit this on Colab — edit on PC, it auto-syncs!
═══════════════════════════════════════════════════════════════
"""

import os
import base64
import cv2
import math
import time
import random
import subprocess
import shutil
import json

# ── PyAV (frame-accurate FFmpeg bindings) with OpenCV fallback ──
_HAS_PYAV = False
try:
    import av as _av
    _HAS_PYAV = True
except ImportError:
    _av = None

# ═══════════════════════════════════════
# QUALITY PRESETS (CPU fallback)
# ═══════════════════════════════════════
QUALITY_PRESETS_CPU = {
    "low":    {"crf": 28, "preset": "fast"},
    "medium": {"crf": 23, "preset": "medium"},
    "high":   {"crf": 18, "preset": "slow"},
    "ultra":  {"crf": 10, "preset": "slower"},
}

# GPU presets — using NVIDIA NVENC constant-quality mode
QUALITY_PRESETS_GPU = {
    "low":    {"cq": 28, "preset": "p4"},
    "medium": {"cq": 23, "preset": "p5"},
    "high":   {"cq": 18, "preset": "p6"},
    "ultra":  {"cq": 14, "preset": "p7"},
}

RESOLUTION_MAP = {"720p": 720, "1080p": 1080, "1440p": 1440, "4k": 2160, "8k": 4320}

AUDIO_PRESETS = {
    "low":    {"codec": "aac", "bitrate": "128k"},
    "medium": {"codec": "aac", "bitrate": "192k"},
    "high":   {"codec": "aac", "bitrate": "256k"},
    "ultra":  {"codec": "aac", "bitrate": "320k"},
}

DEFAULT_LAST_DURATION = 0.5
TIME_EPSILON = 0.001


def _round_time(value):
    return round(float(value or 0) * 1000) / 1000


def _normalize_box(box):
    box = box or {}
    return {
        'x': round(float(box.get('x', 0) or 0)),
        'y': round(float(box.get('y', 0) or 0)),
        'w': round(float(box.get('w', 0) or 0)),
        'h': round(float(box.get('h', 0) or 0)),
    }


def _normalize_source_keyframes(keyframes, previous_keyframes=None):
    previous_keyframes = previous_keyframes or []
    prev_by_id = {kf.get('source_id'): kf for kf in previous_keyframes if kf.get('source_id')}
    sortable = [kf for kf in (keyframes or []) if kf is not None and kf.get('time') is not None]
    sortable.sort(key=lambda item: float(item.get('time', 0) or 0))
    max_label = 0
    for keyframe in sortable + previous_keyframes:
        try:
            max_label = max(max_label, int(keyframe.get('label_number', 0) or 0))
        except Exception:
            pass
    next_label = max_label + 1
    normalized = []
    for index, keyframe in enumerate(sortable):
        label_number = keyframe.get('label_number')
        try:
            label_number = int(label_number)
        except Exception:
            label_number = None
        prev_match = prev_by_id.get(keyframe.get('source_id'))
        if label_number is None and prev_match is not None:
            try:
                label_number = int(prev_match.get('label_number'))
            except Exception:
                label_number = None
        if label_number is None:
            label_number = next_label
            next_label += 1
        normalized.append({
            **keyframe,
            'time': _round_time(keyframe.get('time', 0)),
            'box': _normalize_box(keyframe.get('box')),
            'source_id': keyframe.get('source_id') or f"src_{int(time.time() * 1000)}_{index}",
            'label_number': label_number,
        })
    return normalized


def _build_output_blocks(source_keyframes, output_blocks=None, clip_start=None, clip_end=None):
    source_keyframes = _normalize_source_keyframes(source_keyframes)
    source_by_id = {kf['source_id']: kf for kf in source_keyframes}
    defaults = {}
    for index, keyframe in enumerate(source_keyframes):
        next_keyframe = source_keyframes[index + 1] if index + 1 < len(source_keyframes) else None
        duration = _round_time((next_keyframe['time'] - keyframe['time']) if next_keyframe else DEFAULT_LAST_DURATION)
        if next_keyframe is None and clip_end is not None and float(clip_end) > keyframe['time']:
            duration = _round_time(float(clip_end) - keyframe['time'])
        if index == 0 and clip_start is not None and float(clip_start) > keyframe['time']:
            duration = max(TIME_EPSILON, _round_time(duration - (float(clip_start) - keyframe['time'])))
        defaults[keyframe['source_id']] = max(TIME_EPSILON, duration or DEFAULT_LAST_DURATION)
    blocks = []
    seen_originals = set()
    for block in output_blocks or []:
        source_id = block.get('source_keyframe_id')
        if not source_id or source_id not in source_by_id:
            continue
        copy_index = int(block.get('copy_index', 0) or 0)
        fresh_default = defaults.get(source_id, DEFAULT_LAST_DURATION)
        # Preserve user-explicitly-set duration; otherwise always use fresh default
        if block.get('_userOverrideDuration'):
            use_duration = block.get('duration', fresh_default)
        else:
            use_duration = fresh_default
        blocks.append({
            **block,
            'instance_id': block.get('instance_id') or f"blk_{int(time.time() * 1000)}_{random.randint(1000, 9999)}",
            'source_keyframe_id': source_id,
            'copy_index': copy_index,
            'duration': max(TIME_EPSILON, _round_time(use_duration)),
            'audio_enabled': block.get('audio_enabled', True) is not False,
            'deleted': bool(block.get('deleted', False)),
            'removed': bool(block.get('removed', False)),
        })
        if copy_index == 0:
            seen_originals.add(source_id)
    for keyframe in source_keyframes:
        if keyframe['source_id'] in seen_originals:
            continue
        blocks.append({
            'instance_id': f"blk_{int(time.time() * 1000)}_{random.randint(1000, 9999)}",
            'source_keyframe_id': keyframe['source_id'],
            'copy_index': 0,
            'duration': defaults[keyframe['source_id']],
            'audio_enabled': True,
            'deleted': False,
            'removed': False,
            'source_start': keyframe['time'],
            'source_end': _round_time(keyframe['time'] + defaults[keyframe['source_id']]),
        })
    refreshed = []
    copy_counts = {}
    seen_originals = set()
    lane_cursor = 0.0
    export_cursor = 0.0
    for block in blocks:
        source_keyframe = source_by_id[block['source_keyframe_id']]
        copy_index = int(block.get('copy_index', 0) or 0)
        if copy_index == 0 and block['source_keyframe_id'] in seen_originals:
            copy_index = copy_counts.get(block['source_keyframe_id'], 0) + 1
            copy_counts[block['source_keyframe_id']] = copy_index
        elif copy_index > 0:
            copy_counts[block['source_keyframe_id']] = copy_counts.get(block['source_keyframe_id'], 0) + 1
            copy_index = max(copy_index, copy_counts[block['source_keyframe_id']])
        else:
            seen_originals.add(block['source_keyframe_id'])
            copy_counts.setdefault(block['source_keyframe_id'], 0)
        duration = max(TIME_EPSILON, _round_time(block.get('duration', defaults[block['source_keyframe_id']])))
        source_start = _round_time(source_keyframe['time'])
        if clip_start is not None and source_start < float(clip_start):
            source_start = _round_time(float(clip_start))
        source_end = _round_time(source_start + duration)
        if clip_end is not None and source_end > float(clip_end):
            source_end = _round_time(float(clip_end))
            duration = max(TIME_EPSILON, _round_time(source_end - source_start))
        lane_start = None if block.get('deleted') else _round_time(lane_cursor)
        lane_end = None if block.get('deleted') else _round_time(lane_cursor + duration)
        if not block.get('deleted'):
            lane_cursor = lane_end
        export_visible = (not block.get('deleted')) and (not block.get('removed'))
        export_start = _round_time(export_cursor) if export_visible else None
        export_end = _round_time(export_cursor + duration) if export_visible else None
        if export_visible:
            export_cursor = export_end
        refreshed.append({
            **block,
            'copy_index': copy_index,
            'source_start': source_start,
            'source_end': source_end,
            'duration': duration,
            'timeline_start': lane_start,
            'timeline_end': lane_end,
            'export_timeline_start': export_start,
            'export_timeline_end': export_end,
        })
    return [
        block for block in refreshed
        if not block.get('deleted')
        and not block.get('removed')
        and float(block.get('duration', 0) or 0) > TIME_EPSILON
    ], source_keyframes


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
        parsed = []
        for token in raw_value.replace('|', ',').replace(' ', ',').split(','):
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
        import numpy as np
        mask_bytes = base64.b64decode(mask_b64)
        mask_arr = np.frombuffer(mask_bytes, dtype=np.uint8)
        mask_img = cv2.imdecode(mask_arr, cv2.IMREAD_GRAYSCALE)
        if mask_img is None:
            return None
        return mask_img.astype(np.float32) / 255.0
    except Exception as mask_err:
        print(f"[GRADING] Static mask decode failed: {mask_err}")
        return None


def _build_grading_runtime(grading):
    grading = grading or {}
    if not grading or not grading.get('enabled'):
        return None

    from services.grading.core.grade_pipeline import apply_grading_pipeline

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

    if dynamic_mask_mode in ('yolo', 'hybrid'):
        try:
            from services.ai.ai_tracker import _model_manager
            runtime['yolo_model_obj'] = _model_manager.get_model(runtime['yolo_model'])
        except Exception as model_err:
            print(f"[GRADING] YOLO mask model unavailable on cloud exporter: {model_err}")
            runtime['dynamic_mask_mode'] = None
    elif dynamic_mask_mode == 'sam3':
        print('[GRADING] SAM3 dynamic mask is not available in cloud exporter yet, using static/global grading only')
        runtime['dynamic_mask_mode'] = None

    print(f"[GRADING] enabled mode={dynamic_mask_mode or 'global/static'} masked_layers={masked_layers_needed}")
    return runtime


def _build_dynamic_mask(frame_bgr, runtime):
    import numpy as np

    mode = runtime.get('dynamic_mask_mode')
    if mode in ('yolo', 'hybrid'):
        result = runtime['yolo_model_obj'](frame_bgr, conf=runtime['conf_threshold'], verbose=False)
        h, w = frame_bgr.shape[:2]
        merged = np.zeros((h, w), dtype=np.float32)
        if result and len(result) > 0:
            item = result[0]
            if hasattr(item, 'masks') and item.masks is not None:
                mask_data = item.masks.data
                for mi in range(mask_data.shape[0]):
                    cls_id = int(item.boxes.cls[mi].item()) if mi < len(item.boxes.cls) else -1
                    if runtime['class_ids'] and cls_id not in runtime['class_ids']:
                        continue
                    mask_np = mask_data[mi].cpu().numpy()
                    resized = cv2.resize(mask_np, (w, h), interpolation=cv2.INTER_NEAREST)
                    merged = np.maximum(merged, (resized > 0.5).astype(np.float32))
        return merged

    return None


def _apply_grading_to_bgr(frame_bgr, grading_runtime, output_frame_index, force_mask_update=False):
    if not grading_runtime:
        return frame_bgr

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
                print(f"[GRADING] Dynamic mask failed on frame {output_frame_index}: {mask_err}")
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

# ═══════════════════════════════════════
# EASING FUNCTIONS (all 33 — matches frontend)
# ═══════════════════════════════════════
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


# ═══════════════════════════════════════
# CAMERA FILTERS (Smooth + Anti-Jitter)
# ═══════════════════════════════════════
class CameraFilters:
    def __init__(self, smooth_en, smooth_str, jitter_en, jitter_dz):
        self.s_en = smooth_en
        self.s_str = float(smooth_str)
        self.j_en = jitter_en
        self.j_dz = int(jitter_dz)
        self.smooth_x = None
        self.smooth_y = None
        self.last_box = None

    def apply(self, box):
        if not box:
            return box
        # Anti-Jitter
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
        # Smooth EMA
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


# ═══════════════════════════════════════
# GPU DETECTION
# ═══════════════════════════════════════
def detect_gpu_encoder():
    """Check if NVIDIA GPU encoder is available via FFmpeg."""
    try:
        result = subprocess.run(
            ['ffmpeg', '-hide_banner', '-encoders'],
            capture_output=True, text=True, timeout=10
        )
        output = result.stdout + result.stderr
        has_h264 = 'h264_nvenc' in output
        has_hevc = 'hevc_nvenc' in output
        return {
            'h264_nvenc': has_h264,
            'hevc_nvenc': has_hevc,
            'any_gpu': has_h264 or has_hevc,
        }
    except Exception:
        return {'h264_nvenc': False, 'hevc_nvenc': False, 'any_gpu': False}


def _pick_encoder(codec_pref, gpu_info):
    """Pick the best encoder based on user preference and GPU availability."""
    if codec_pref == 'h265':
        if gpu_info.get('hevc_nvenc'):
            return 'hevc_nvenc', 'gpu'
        return 'libx265', 'cpu'
    else:  # h264
        if gpu_info.get('h264_nvenc'):
            return 'h264_nvenc', 'gpu'
        return 'libx264', 'cpu'


# ═══════════════════════════════════════
# MAIN EXPORT FUNCTION
# ═══════════════════════════════════════
def run_gpu_export(video_path, config, job):
    """
    Full export pipeline: crop + easing + encode + save to Drive.
    
    Args:
        video_path: Path to source video (local or Drive path)
        config: Export configuration dict with keyframes, quality, etc.
        job: Mutable job dict for progress reporting
    """
    try:
        source_keyframes = config.get('source_keyframes') or config.get('keyframes', [])
        player = config.get('player', {})
        aspect = float(config.get('aspect', 9/16))
        start_time = float(config.get('start_time') or 0)
        end_time = float(config.get('end_time') or 0)
        quality_name = config.get('quality_name', 'high')
        codec_pref = config.get('codec', 'h264')  # 'h264' or 'h265'
        easing_type = config.get('easing', 'ease_out_cubic')
        smooth_enabled = config.get('smooth_enabled', True)
        smooth_strength = float(config.get('smooth_strength', 0.85))
        jitter_enabled = config.get('jitter_enabled', False)
        jitter_deadzone = int(config.get('jitter_deadzone', 3))
        res_name = config.get('resolution', '1080p')
        save_to = config.get('save_to', 'drive')  # 'drive' or 'download'
        drive_folder = config.get('drive_folder', 'FrameRiot_Exports')

        if not source_keyframes:
            job['status'] = 'error'
            job['message'] = 'No keyframes provided'
            return
        if not player or not player.get('w'):
            job['status'] = 'error'
            job['message'] = 'Player dimensions missing'
            return

        # ═══ SETUP ═══
        job['status'] = 'preparing'
        job['message'] = '🔧 Preparing export...'
        job['progress'] = 5

        output_blocks, keyframes = _build_output_blocks(
            source_keyframes,
            config.get('output_blocks'),
            clip_start=start_time if end_time > start_time else None,
            clip_end=end_time if end_time > start_time else None,
        )
        if not output_blocks:
            job['status'] = 'error'
            job['message'] = 'No output blocks provided'
            return
        grading_runtime = _build_grading_runtime(config.get('grading'))
        ease_fn = EASINGS.get(easing_type, EASINGS['ease_out_cubic'])
        camera_filters = CameraFilters(smooth_enabled, smooth_strength, jitter_enabled, jitter_deadzone)

        # Resolution
        target_w = RESOLUTION_MAP.get(res_name, 1080)
        target_w = target_w if target_w % 2 == 0 else target_w - 1
        target_h = int(round(target_w / aspect))
        target_h = target_h if target_h % 2 == 0 else target_h - 1

        # Probe source video
        probe = subprocess.check_output([
            'ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height', '-of', 'csv=s=x:p=0', video_path
        ], universal_newlines=True).strip()
        orig_w, orig_h = map(int, probe.split('x'))
        sx = orig_w / player['w']
        sy = orig_h / player['h']

        # ═══ DETECT ENCODER ═══
        gpu_info = detect_gpu_encoder()
        encoder, hw_type = _pick_encoder(codec_pref, gpu_info)
        job['message'] = f'🎮 Using {encoder} ({hw_type.upper()}) encoder'
        job['progress'] = 8
        print(f"[EXPORTER] Encoder: {encoder} ({hw_type}), Resolution: {target_w}x{target_h}")

        # Quality params
        if hw_type == 'gpu':
            qp = QUALITY_PRESETS_GPU.get(quality_name, QUALITY_PRESETS_GPU['high'])
        else:
            qp = QUALITY_PRESETS_CPU.get(quality_name, QUALITY_PRESETS_CPU['high'])
        ap = AUDIO_PRESETS.get(quality_name, AUDIO_PRESETS['high'])

        # ═══ KEYFRAME INTERPOLATION ═══
        def get_crop_at_time(t):
            if not keyframes:
                return None
            if not smooth_enabled:
                active = None
                for kf in reversed(keyframes):
                    if kf['time'] <= t:
                        active = kf
                        break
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

        # ═══ OPEN VIDEO (PyAV frame-accurate or OpenCV fallback) ═══
        if _HAS_PYAV:
            try:
                container = _av.open(video_path, options={"threads": "auto"})
                video_stream = container.streams.video[0]
                video_stream.thread_type = "AUTO"
                fps = float(video_stream.average_rate or video_stream.rate or 30)
                _pyav_time_base = float(video_stream.time_base)
                _using_pyav = True
                print(f"[EXPORTER] Opened with PyAV (frame-accurate sync)")
            except Exception as pyav_err:
                print(f"[EXPORTER] PyAV open failed ({pyav_err}), falling back to OpenCV")
                _using_pyav = False
                cap = cv2.VideoCapture(video_path)
                if not cap.isOpened():
                    job['status'] = 'error'
                    job['message'] = f'Cannot open video: {video_path}'
                    return
                fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        else:
            _using_pyav = False
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                job['status'] = 'error'
                job['message'] = f'Cannot open video: {video_path}'
                return
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

        base = os.path.splitext(os.path.basename(video_path))[0]
        tmp_dir = '/tmp/frameriort_export'
        os.makedirs(tmp_dir, exist_ok=True)

        # ═══ EXTRACT AUDIO ═══
        job['message'] = '🎵 Extracting audio...'
        job['progress'] = 10
        audio_parts = []
        for block_idx, block in enumerate(output_blocks):
            audio_part = os.path.join(tmp_dir, f"{base}_audio_{block_idx}.wav")
            block_dur = max(0.01, float(block.get('duration', 0) or 0))
            if block.get('audio_enabled', True) is False:
                subprocess.run([
                    'ffmpeg', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                    '-t', str(block_dur),
                    '-c:a', 'pcm_s16le',
                    '-ar', '48000', '-ac', '2', audio_part
                ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            else:
                subprocess.run([
                    'ffmpeg', '-y', '-ss', str(block['source_start']), '-i', video_path,
                    '-t', str(block_dur), '-vn',
                    '-af', 'aresample=async=1:first_pts=0',
                    '-c:a', 'pcm_s16le',
                    '-ar', '48000', '-ac', '2', audio_part
                ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if os.path.exists(audio_part):
                audio_parts.append(audio_part)

        audio_path = os.path.join(tmp_dir, f"{base}_audio.aac")
        if len(audio_parts) == 1:
            subprocess.run(['ffmpeg', '-y', '-i', audio_parts[0], '-c:a', ap.get('codec', 'aac'), '-b:a', ap.get('bitrate', '192k'), '-af', 'aresample=async=1:first_pts=0', audio_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        elif len(audio_parts) > 1:
            concat_list = os.path.join(tmp_dir, f"{base}_audio_list.txt")
            with open(concat_list, 'w', encoding='utf-8') as f:
                for part in audio_parts:
                    f.write(f"file '{part}'\n")
            subprocess.run([
                'ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', concat_list,
                '-c:a', 'aac', '-b:a', ap['bitrate'],
                '-af', 'aresample=async=1:first_pts=0', audio_path
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                os.remove(concat_list)
            except Exception:
                pass

        # ═══ BUILD FFMPEG ENCODE COMMAND ═══
        video_only = os.path.join(tmp_dir, f"{base}_video.mp4")

        ffmpeg_cmd = [
            'ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
            '-s', f'{target_w}x{target_h}', '-r', str(fps), '-i', 'pipe:0',
        ]

        if hw_type == 'gpu':
            ffmpeg_cmd += [
                '-c:v', encoder,
                '-preset', qp['preset'],
                '-tune', 'hq',
                '-rc', 'vbr',
                '-cq', str(qp['cq']),
                '-b:v', '0',
                '-pix_fmt', 'yuv420p',
            ]
        else:
            ffmpeg_cmd += [
                '-c:v', encoder,
                '-preset', qp['preset'],
                '-crf', str(qp['crf']),
                '-pix_fmt', 'yuv420p',
                '-g', '30', '-bf', '2',
            ]

        ffmpeg_cmd += ['-movflags', '+faststart', '-an', video_only]

        ffmpeg_proc = subprocess.Popen(
            ffmpeg_cmd, stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )

        # ═══ FRAME LOOP ═══
        job['status'] = 'exporting'
        job['message'] = f'🎬 Exporting with {encoder}...'
        job['progress'] = 15

        frame_count = 0
        total_frames = sum(max(1, int(round(float(block.get('duration', 0) or 0) * fps))) for block in output_blocks)
        t_start = time.time()

        def _pyav_read_frames(start_sec, num_frames):
            """PyAV frame-accurate sequential decode from start_sec."""
            target_pts = int(start_sec / _pyav_time_base)
            container.seek(target_pts, stream=video_stream, backward=True)
            half_frame = 0.5 / fps
            yielded = 0
            last_frame = None
            for frame in container.decode(video_stream):
                ft = float(frame.pts * _pyav_time_base) if frame.pts is not None else -1.0
                if ft < (start_sec - half_frame):
                    continue
                img = frame.to_ndarray(format='bgr24')
                last_frame = img
                yield img
                yielded += 1
                if yielded >= num_frames:
                    break
            
            if yielded < num_frames and last_frame is not None:
                while yielded < num_frames:
                    yield last_frame
                    yielded += 1

        for block_idx, block in enumerate(output_blocks):
            if job.get('cancel', False):
                job['status'] = 'cancelled'
                job['message'] = f'🛑 Cancelled at frame {frame_count}'
                try:
                    ffmpeg_proc.stdin.close()
                    ffmpeg_proc.kill()
                except:
                    pass
                if _using_pyav:
                    container.close()
                else:
                    cap.release()
                return

            block_start = float(block['source_start'])
            block_end = float(block['source_end'])
            block_frames = max(1, int(round(float(block.get('duration', 0) or 0) * fps)))

            if _using_pyav:
                frame_iter = _pyav_read_frames(block_start, block_frames)
            else:
                cap.set(cv2.CAP_PROP_POS_MSEC, block_start * 1000)
                def _cv_iter(n):
                    yielded = 0
                    last_frame = None
                    for _ in range(n):
                        ret, f = cap.read()
                        if not ret or f is None: break
                        last_frame = f
                        yield f
                        yielded += 1
                    if yielded < n and last_frame is not None:
                        while yielded < n:
                            yield last_frame
                            yielded += 1
                frame_iter = _cv_iter(block_frames)

            fi = 0
            for frame in frame_iter:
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
                if cx + cw > orig_w:
                    cw = orig_w - cx
                if cy + ch > orig_h:
                    ch = orig_h - cy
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
                    resized = _apply_grading_to_bgr(resized, grading_runtime, frame_count, force_mask_update=force_mask)

                try:
                    ffmpeg_proc.stdin.write(resized.tobytes())
                except BrokenPipeError:
                    break

                frame_count += 1

                if frame_count % 50 == 0:
                    elapsed = time.time() - t_start
                    current_fps = frame_count / max(0.1, elapsed)
                    progress = 15 + int((frame_count / max(1, total_frames)) * 75)
                    job['progress'] = min(92, progress)
                    job['message'] = (
                        f'🎬 {encoder} | Frame {frame_count}/{total_frames} | '
                        f'{current_fps:.0f}fps | block {block_idx + 1}/{len(output_blocks)}'
                    )
                    job['stats'] = {
                        'encoder': encoder,
                        'hw_type': hw_type,
                        'frames_done': frame_count,
                        'total_frames': total_frames,
                        'fps': round(current_fps, 1),
                        'elapsed': round(elapsed, 1),
                    }

        cap.release()
        # Safely close stdin (may already be closed if BrokenPipeError occurred)
        try:
            if ffmpeg_proc.stdin and not ffmpeg_proc.stdin.closed:
                ffmpeg_proc.stdin.close()
        except Exception:
            pass
        # Wait for ffmpeg to finish (don't use communicate — stdin already closed)
        try:
            ffmpeg_proc.wait(timeout=120)
        except Exception:
            try:
                ffmpeg_proc.kill()
            except Exception:
                pass

        elapsed = time.time() - t_start
        avg_fps = frame_count / max(0.1, elapsed)

        # Guard: if no frames were written, video file won't exist
        if frame_count == 0:
            job['status'] = 'error'
            job['message'] = f'No frames exported — check start_time ({start_time}) / end_time ({end_time})'
            return

        print(f"[EXPORTER] ✅ Video pipe done — {frame_count} frames in {elapsed:.1f}s ({avg_fps:.0f}fps)")

        # ═══ MUX AUDIO + VIDEO ═══
        job['message'] = '🔀 Muxing audio + video...'
        job['progress'] = 93

        final_tmp = os.path.join(tmp_dir, f"{base}_export.mp4")
        if os.path.exists(audio_path) and os.path.exists(video_only):
            subprocess.run([
                'ffmpeg', '-y', '-i', video_only, '-i', audio_path,
                '-c:v', 'copy', '-c:a', 'copy',
                '-movflags', '+faststart', '-shortest', final_tmp
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                os.remove(video_only)
            except:
                pass
            try:
                os.remove(audio_path)
            except:
                pass
        elif os.path.exists(video_only):
            shutil.move(video_only, final_tmp)
        for audio_part in audio_parts:
            try:
                if os.path.exists(audio_part):
                    os.remove(audio_part)
            except:
                pass

        if not os.path.exists(final_tmp):
            job['status'] = 'error'
            job['message'] = 'Export failed: output file not created'
            return

        file_mb = os.path.getsize(final_tmp) / (1024 * 1024)

        # ═══ SAVE TO DESTINATION ═══
        if save_to == 'drive':
            job['message'] = '📁 Saving to Google Drive...'
            job['progress'] = 95

            drive_export_dir = f'/content/drive/MyDrive/{drive_folder}'
            os.makedirs(drive_export_dir, exist_ok=True)

            # Generate unique filename
            timestamp = int(time.time()) % 100000
            final_name = f"{base}_gpu_{timestamp}.mp4"
            drive_path = os.path.join(drive_export_dir, final_name)

            shutil.copy2(final_tmp, drive_path)
            try:
                os.remove(final_tmp)
            except:
                pass

            job['status'] = 'done'
            job['progress'] = 100
            job['message'] = f'✅ Saved to Drive → {drive_folder}/{final_name}'
            job['output'] = {
                'path': drive_path,
                'drive_folder': drive_folder,
                'filename': final_name,
                'size_mb': round(file_mb, 1),
                'frames': frame_count,
                'encoder': encoder,
                'hw_type': hw_type,
                'fps': round(avg_fps, 1),
                'elapsed': round(elapsed, 1),
                'save_to': 'drive',
            }
            print(f"[EXPORTER] ✅ Saved to Drive: {drive_path} ({file_mb:.1f}MB)")

        else:
            # Keep in tmp for download
            job['status'] = 'done'
            job['progress'] = 100
            job['message'] = f'✅ Export ready for download ({file_mb:.1f}MB)'
            job['output'] = {
                'path': final_tmp,
                'size_mb': round(file_mb, 1),
                'frames': frame_count,
                'encoder': encoder,
                'hw_type': hw_type,
                'fps': round(avg_fps, 1),


                'elapsed': round(elapsed, 1),
                'save_to': 'local',
            }
            print(f"[EXPORTER] ✅ Export done: {final_tmp} ({file_mb:.1f}MB)")

    except Exception as e:
        import traceback
        traceback.print_exc()
        job['status'] = 'error'
        job['message'] = f'Export error: {str(e)}'
    finally:
        try:
            if 'cap' in locals() and cap is not None:
                cap.release()
        except Exception:
            pass
        try:
            if 'ffmpeg_proc' in locals() and ffmpeg_proc is not None:
                if ffmpeg_proc.stdin and not ffmpeg_proc.stdin.closed:
                    ffmpeg_proc.stdin.close()
                ffmpeg_proc.kill()
        except Exception:
            pass


# ═══════════════════════════════════════
# BATCH EXPORT (Multiple Clips → Separate or Merge)
# ═══════════════════════════════════════
def run_batch_gpu_export(video_path, clips, batch_config, job):
    """
    Export multiple dynamic clips on GPU, then optionally merge.
    
    Args:
        video_path: Path to source video
        clips: List of clip dicts (each has keyframes, start_time, end_time, etc.)
        batch_config: {mode, codec, quality_name, resolution, save_to, drive_folder, ...}
        job: Mutable job dict for progress
    """
    try:
        mode = batch_config.get('mode', 'separate')  # 'separate' or 'merge'
        codec = batch_config.get('codec', 'h264')
        quality_name = batch_config.get('quality_name', 'high')
        resolution = batch_config.get('resolution', '1080p')
        save_to = batch_config.get('save_to', 'drive')
        drive_folder = batch_config.get('drive_folder', 'FrameRiot_Exports')
        easing_type = batch_config.get('easing', 'ease_out_cubic')
        smooth_enabled = batch_config.get('smooth_enabled', True)
        smooth_strength = float(batch_config.get('smooth_strength', 0.85))
        jitter_enabled = batch_config.get('jitter_enabled', False)
        jitter_deadzone = int(batch_config.get('jitter_deadzone', 3))

        total_clips = len(clips)
        if total_clips == 0:
            job['status'] = 'error'
            job['message'] = 'No clips to export'
            return

        job['status'] = 'exporting'
        job['message'] = f'🎬 Batch GPU Export — {total_clips} clips ({mode})'
        job['progress'] = 5
        print(f"[BATCH-EXPORT] {total_clips} clips, mode={mode}")

        exported_files = []
        base = os.path.splitext(os.path.basename(video_path))[0]
        tmp_dir = '/tmp/frameriort_batch'
        os.makedirs(tmp_dir, exist_ok=True)

        for clip_idx, clip in enumerate(clips):
            if job.get('cancel', False):
                job['status'] = 'cancelled'
                job['message'] = f'🛑 Cancelled at clip {clip_idx+1}/{total_clips}'
                return

            # Build per-clip config from batch defaults + clip overrides
            clip_config = {
                'keyframes': clip.get('keyframes', []),
                'source_keyframes': clip.get('source_keyframes') or clip.get('keyframes', []),
                'output_blocks': clip.get('output_blocks', []),
                'player': clip.get('player', batch_config.get('player', {})),
                'aspect': float(clip.get('aspect', batch_config.get('aspect', 9/16))),
                'start_time': clip.get('start_time'),
                'end_time': clip.get('end_time'),
                'quality_name': quality_name,
                'codec': codec,
                'easing': clip.get('easing', easing_type),
                'smooth_enabled': clip.get('smooth_enabled', smooth_enabled),
                'smooth_strength': clip.get('smooth_strength', smooth_strength),
                'jitter_enabled': clip.get('jitter_enabled', jitter_enabled),
                'jitter_deadzone': clip.get('jitter_deadzone', jitter_deadzone),
                'grading': clip.get('grading') or batch_config.get('grading'),
                'resolution': resolution,
                'save_to': 'local',  # Save to tmp first, merge later
                'drive_folder': drive_folder,
            }

            # Create a sub-job for this clip
            clip_job = {
                'status': 'queued', 'progress': 0,
                'message': '', 'cancel': False,
                'output': None, 'stats': {},
            }

            # Redirect cancel from parent
            clip_job_ref = clip_job  # reference

            per_clip_progress_base = int((clip_idx / total_clips) * 90) + 5
            per_clip_progress_range = int(90 / total_clips)

            job['message'] = f'🎬 Clip {clip_idx+1}/{total_clips}...'
            job['progress'] = per_clip_progress_base

            # Run single clip export
            run_gpu_export(video_path, clip_config, clip_job)

            # Check result
            if clip_job['status'] == 'error':
                print(f"  ⚠️ Clip {clip_idx+1} failed: {clip_job['message']}")
                continue

            if clip_job.get('output', {}).get('path'):
                clip_path = clip_job['output']['path']
                # Rename to numbered file
                cn = clip.get('clip_number', clip_idx + 1)
                dst = os.path.join(tmp_dir, f"{base}_gpu_{cn:03d}.mp4")
                try:
                    if os.path.exists(dst):
                        os.remove(dst)
                    shutil.move(clip_path, dst)
                    exported_files.append(dst)
                except Exception:
                    exported_files.append(clip_path)

            # Update parent progress
            job['progress'] = per_clip_progress_base + per_clip_progress_range

        if not exported_files:
            job['status'] = 'error'
            job['message'] = 'No clips exported successfully'
            return

        # ═══ MERGE if requested ═══
        final_path = None
        if mode == 'merge' and len(exported_files) > 1:
            job['message'] = '🔀 Merging all clips...'
            job['progress'] = 93

            concat_list = os.path.join(tmp_dir, f"{base}_concat.txt")
            with open(concat_list, 'w') as f:
                for ef in exported_files:
                    f.write(f"file '{ef}'\n")

            merged_out = os.path.join(tmp_dir, f"{base}_gpu_merged.mp4")
            proc = subprocess.Popen([
                'ffmpeg', '-y', '-f', 'concat', '-safe', '0',
                '-i', concat_list, '-c', 'copy',
                '-movflags', '+faststart', merged_out
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            proc.communicate(timeout=120)

            try:
                os.remove(concat_list)
            except:
                pass
            for ef in exported_files:
                try:
                    os.remove(ef)
                except:
                    pass

            if proc.returncode == 0 and os.path.exists(merged_out):
                final_path = merged_out
            else:
                job['status'] = 'error'
                job['message'] = 'Merge failed'
                return

        # ═══ SAVE TO DESTINATION ═══
        job['progress'] = 95
        timestamp = int(time.time()) % 100000

        if mode == 'merge' and final_path:
            # Save single merged file
            _save_export_output(final_path, base, f"merged_{timestamp}",
                                save_to, drive_folder, job, total_clips, len(exported_files))
        else:
            # Save separate files
            drive_export_dir = f'/content/drive/MyDrive/{drive_folder}'
            if save_to == 'drive':
                # Mount drive if needed
                try:
                    from google.colab import drive
                    drive.mount('/content/drive', force_remount=False)
                except:
                    pass
                os.makedirs(drive_export_dir, exist_ok=True)

            saved_files = []
            for ef in exported_files:
                fname = os.path.basename(ef).replace('.mp4', f'_{timestamp}.mp4')
                if save_to == 'drive':
                    dst = os.path.join(drive_export_dir, fname)
                    shutil.copy2(ef, dst)
                    saved_files.append(dst)
                    try:
                        os.remove(ef)
                    except:
                        pass
                else:
                    saved_files.append(ef)

            job['status'] = 'done'
            job['progress'] = 100
            save_msg = f"📁 {drive_folder}/" if save_to == 'drive' else "💾 "
            job['message'] = f'✅ {len(saved_files)} clips exported → {save_msg}'
            job['output'] = {
                'files': saved_files,
                'total': total_clips,
                'exported': len(saved_files),
                'save_to': save_to,
                'drive_folder': drive_folder,
            }
            print(f"[BATCH-EXPORT] ✅ {len(saved_files)} clips saved")

    except Exception as e:
        import traceback
        traceback.print_exc()
        job['status'] = 'error'
        job['message'] = f'Batch export error: {str(e)}'


def _save_export_output(file_path, base, suffix, save_to, drive_folder, job, total, exported):
    """Helper to save a final export file to Drive or keep local."""
    file_mb = os.path.getsize(file_path) / (1024 * 1024)

    if save_to == 'drive':
        try:
            from google.colab import drive
            drive.mount('/content/drive', force_remount=False)
        except:
            pass

        drive_export_dir = f'/content/drive/MyDrive/{drive_folder}'
        os.makedirs(drive_export_dir, exist_ok=True)

        final_name = f"{base}_gpu_{suffix}.mp4"
        drive_path = os.path.join(drive_export_dir, final_name)
        shutil.copy2(file_path, drive_path)
        try:
            os.remove(file_path)
        except:
            pass

        job['status'] = 'done'
        job['progress'] = 100
        job['message'] = f'✅ Saved to Drive → {drive_folder}/{final_name} ({file_mb:.1f}MB)'
        job['output'] = {
            'path': drive_path, 'drive_folder': drive_folder,
            'filename': final_name, 'size_mb': round(file_mb, 1),
            'total': total, 'exported': exported, 'save_to': 'drive',
        }
    else:
        job['status'] = 'done'
        job['progress'] = 100
        job['message'] = f'✅ Export ready ({file_mb:.1f}MB)'
        job['output'] = {
            'path': file_path, 'size_mb': round(file_mb, 1),
            'total': total, 'exported': exported, 'save_to': 'local',
        }


# ═══════════════════════════════════════
# SEGMENT CUT EXPORT (Keep/Remove Segments)
# ═══════════════════════════════════════
def run_segment_gpu_export(video_path, config, job):
    """
    Segment cut export: only KEEP segments are rendered + concat.
    
    Args:
        video_path: Path to source video
        config: Export config with 'segments' (list of {start, end, state:'keep'})
        job: Mutable job dict
    """
    try:
        segments = config.get('segments', [])
        source_keyframes = config.get('source_keyframes') or config.get('keyframes', [])
        player = config.get('player', {})
        aspect = float(config.get('aspect', 9/16))
        quality_name = config.get('quality_name', 'high')
        codec_pref = config.get('codec', 'h264')
        easing_type = config.get('easing', 'ease_out_cubic')
        smooth_enabled = config.get('smooth_enabled', True)
        smooth_strength = float(config.get('smooth_strength', 0.85))
        jitter_enabled = config.get('jitter_enabled', False)
        jitter_deadzone = int(config.get('jitter_deadzone', 3))
        start_time = float(config.get('start_time') or 0)
        end_time = float(config.get('end_time') or 0)
        res_name = config.get('resolution', '1080p')
        save_to = config.get('save_to', 'drive')
        drive_folder = config.get('drive_folder', 'FrameRiot_Exports')

        output_blocks, keyframes = _build_output_blocks(
            source_keyframes,
            config.get('output_blocks'),
            clip_start=start_time if end_time > start_time else None,
            clip_end=end_time if end_time > start_time else None,
        )
        if not segments and not output_blocks:
            job['status'] = 'error'
            job['message'] = 'No KEEP segments provided'
            return
        if not player or not player.get('w'):
            job['status'] = 'error'
            job['message'] = 'Player dimensions missing'
            return

        job['status'] = 'preparing'
        job['message'] = '🔧 Preparing segment cut export...'
        job['progress'] = 5

        ease_fn = EASINGS.get(easing_type, EASINGS['ease_out_cubic'])
        camera_filters = CameraFilters(smooth_enabled, smooth_strength, jitter_enabled, jitter_deadzone)

        # Resolution
        target_w = RESOLUTION_MAP.get(res_name, 1080)
        target_w = target_w if target_w % 2 == 0 else target_w - 1
        target_h = int(round(target_w / aspect))
        target_h = target_h if target_h % 2 == 0 else target_h - 1

        # Probe source
        probe = subprocess.check_output([
            'ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height', '-of', 'csv=s=x:p=0', video_path
        ], universal_newlines=True).strip()
        orig_w, orig_h = map(int, probe.split('x'))
        sx = orig_w / player['w']
        sy = orig_h / player['h']

        # GPU detection
        gpu_info = detect_gpu_encoder()
        encoder, hw_type = _pick_encoder(codec_pref, gpu_info)
        if hw_type == 'gpu':
            qp = QUALITY_PRESETS_GPU.get(quality_name, QUALITY_PRESETS_GPU['high'])
        else:
            qp = QUALITY_PRESETS_CPU.get(quality_name, QUALITY_PRESETS_CPU['high'])
        ap = AUDIO_PRESETS.get(quality_name, AUDIO_PRESETS['high'])

        job['message'] = f'🎮 Using {encoder} ({hw_type.upper()}) for segment cut'
        job['progress'] = 8
        print(f"[SEGMENT-EXPORT] {len(output_blocks) if output_blocks else len(segments)} KEEP segs, encoder={encoder}")
        grading_runtime = _build_grading_runtime(config.get('grading'))

        def get_crop_at_time(t):
            if not keyframes:
                return None
            if not smooth_enabled:
                active = None
                for kf in reversed(keyframes):
                    if kf['time'] <= t:
                        active = kf
                        break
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
            r = ease_fn(max(0.0, min(1.0, (t - kf_before['time']) / gap)))
            b1, b2 = kf_before['box'], kf_after['box']
            interp_box = {
                'x': b1['x'] + (b2['x'] - b1['x']) * r,
                'y': b1['y'] + (b2['y'] - b1['y']) * r,
                'w': b1['w'] + (b2['w'] - b1['w']) * r,
                'h': b1['h'] + (b2['h'] - b1['h']) * r,
            }
            return camera_filters.apply(interp_box)

        base = os.path.splitext(os.path.basename(video_path))[0]
        tmp_dir = '/tmp/frameriort_segment'
        os.makedirs(tmp_dir, exist_ok=True)

        total_keep_dur = sum(float(block.get('duration', 0) or 0) for block in output_blocks) if output_blocks else sum(s['end'] - s['start'] for s in segments)

        # ═══ VIDEO: Process KEEP segments (PyAV or OpenCV) ═══
        if _HAS_PYAV:
            try:
                container = _av.open(video_path, options={"threads": "auto"})
                video_stream = container.streams.video[0]
                video_stream.thread_type = "AUTO"
                fps = float(video_stream.average_rate or video_stream.rate or 30)
                _pyav_time_base = float(video_stream.time_base)
                _using_pyav = True
                print(f"[EXPORTER] Segment cut opened with PyAV (frame-accurate sync)")
            except Exception as pyav_err:
                print(f"[EXPORTER] PyAV open failed ({pyav_err}), falling back to OpenCV")
                _using_pyav = False
                cap = cv2.VideoCapture(video_path)
                if not cap.isOpened():
                    job['status'] = 'error'
                    job['message'] = f'Cannot open video: {video_path}'
                    return
                fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        else:
            _using_pyav = False
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                job['status'] = 'error'
                job['message'] = f'Cannot open video: {video_path}'
                return
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

        video_only = os.path.join(tmp_dir, f"{base}_segcut_video.mp4")
        ffmpeg_cmd = [
            'ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
            '-s', f'{target_w}x{target_h}', '-r', str(fps), '-i', 'pipe:0',
        ]
        if hw_type == 'gpu':
            ffmpeg_cmd += ['-c:v', encoder, '-preset', qp['preset'],
                           '-tune', 'hq', '-rc', 'vbr', '-cq', str(qp['cq']),
                           '-b:v', '0', '-pix_fmt', 'yuv420p']
        else:
            ffmpeg_cmd += ['-c:v', encoder, '-preset', qp['preset'],
                           '-crf', str(qp['crf']), '-pix_fmt', 'yuv420p',
                           '-g', '30', '-bf', '2']
        ffmpeg_cmd += ['-movflags', '+faststart', '-an', video_only]

        ffmpeg_proc = subprocess.Popen(
            ffmpeg_cmd, stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )

        job['status'] = 'exporting'
        job['message'] = f'🎬 Segment cut — {encoder}...'
        job['progress'] = 15
        frame_count = 0
        t_start = time.time()

        def _pyav_read_frames_seg(start_sec, num_frames):
            """PyAV frame-accurate sequential decode from start_sec."""
            target_pts = int(start_sec / _pyav_time_base)
            container.seek(target_pts, stream=video_stream, backward=True)
            half_frame = 0.5 / fps
            yielded = 0
            last_frame = None
            for frame in container.decode(video_stream):
                ft = float(frame.pts * _pyav_time_base) if frame.pts is not None else -1.0
                if ft < (start_sec - half_frame):
                    continue
                img = frame.to_ndarray(format='bgr24')
                last_frame = img
                yield img
                yielded += 1
                if yielded >= num_frames:
                    break
            
            if yielded < num_frames and last_frame is not None:
                while yielded < num_frames:
                    yield last_frame
                    yielded += 1

        source_segments = output_blocks if output_blocks else segments
        for seg_idx, seg in enumerate(source_segments):
            if job.get('cancel', False):
                job['status'] = 'cancelled'
                job['message'] = f'\U0001f6d1 Cancelled at segment {seg_idx+1}'
                try:
                    ffmpeg_proc.stdin.close()
                    ffmpeg_proc.kill()
                except:
                    pass
                if _using_pyav:
                    container.close()
                else:
                    cap.release()
                return

            seg_start = float(seg.get('source_start', seg.get('start')))
            seg_end = float(seg.get('source_end', seg.get('end')))
            seg_frames = max(1, int(round(float(seg.get('duration', seg_end - seg_start) or 0) * fps)))

            if _using_pyav:
                frame_iter = _pyav_read_frames_seg(seg_start, seg_frames)
            else:
                cap.set(cv2.CAP_PROP_POS_MSEC, seg_start * 1000)
                def _cv_iter(n):
                    yielded = 0
                    last_frame = None
                    for _ in range(n):
                        ret, f = cap.read()
                        if not ret or f is None: break
                        last_frame = f
                        yield f
                        yielded += 1
                    if yielded < n and last_frame is not None:
                        while yielded < n:
                            yield last_frame
                            yielded += 1
                frame_iter = _cv_iter(seg_frames)

            fi = 0
            for frame in frame_iter:
                current_time = min(seg_end, seg_start + (fi / fps))
                box = get_crop_at_time(current_time)
                if not box:
                    fi += 1
                    continue

                cx = max(0, int(round(box['x'] * sx)))
                cy = max(0, int(round(box['y'] * sy)))
                cw = int(round(box['w'] * sx))
                ch = int(round(box['h'] * sy))
                if cx + cw > orig_w:
                    cw = orig_w - cx
                if cy + ch > orig_h:
                    ch = orig_h - cy
                cw = max(2, cw if cw % 2 == 0 else cw - 1)
                ch = max(2, ch if ch % 2 == 0 else ch - 1)

                cropped = frame[cy:cy+ch, cx:cx+cw]
                if cropped.size == 0:
                    fi += 1
                    continue

                resized = cv2.resize(cropped, (target_w, target_h), interpolation=cv2.INTER_LANCZOS4)
                if grading_runtime:
                    force_mask = (fi == 0)
                    resized = _apply_grading_to_bgr(resized, grading_runtime, frame_count, force_mask_update=force_mask)
                try:
                    ffmpeg_proc.stdin.write(resized.tobytes())
                except BrokenPipeError:
                    break
                frame_count += 1
                fi += 1

            # Progress per segment
            seg_progress = 15 + int(((seg_idx + 1) / len(source_segments)) * 65)
            job['progress'] = min(82, seg_progress)
            elapsed = time.time() - t_start
            cur_fps = frame_count / max(0.1, elapsed)
            job['message'] = f'\U0001f3ac Seg {seg_idx+1}/{len(source_segments)} | {frame_count} frames | {cur_fps:.0f}fps'

        if _using_pyav:
            container.close()
        else:
            cap.release()
        ffmpeg_proc.stdin.close()
        ffmpeg_proc.communicate(timeout=120)

        # ═══ AUDIO: Extract per segment + concat ═══
        job['message'] = '🎵 Extracting audio segments...'
        job['progress'] = 84

        audio_parts = []
        for i, seg in enumerate(source_segments):
            seg_audio = os.path.join(tmp_dir, f"{base}_segaudio_{i}.wav")
            seg_start = float(seg.get('source_start', seg.get('start')))
            seg_end = float(seg.get('source_end', seg.get('end')))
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
            if os.path.exists(seg_audio):
                audio_parts.append(seg_audio)

        final_audio = os.path.join(tmp_dir, f"{base}_segaudio_all.aac")
        if len(audio_parts) == 1:
            subprocess.run(['ffmpeg', '-y', '-i', audio_parts[0], '-c:a', ap.get('codec', 'aac'), '-b:a', ap.get('bitrate', '192k'), '-af', 'aresample=async=1:first_pts=0', final_audio], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        elif len(audio_parts) > 1:
            concat_list = os.path.join(tmp_dir, f"{base}_audiolist.txt")
            with open(concat_list, 'w') as f:
                for ap_path in audio_parts:
                    f.write(f"file '{ap_path}'\n")
            subprocess.run([
                'ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', concat_list,
                '-c:a', 'aac', '-b:a', ap['bitrate'],
                '-af', 'aresample=async=1:first_pts=0', final_audio
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                os.remove(concat_list)
            except:
                pass

        # ═══ MUX ═══
        job['message'] = '🔀 Muxing audio + video...'
        job['progress'] = 90

        final_tmp = os.path.join(tmp_dir, f"{base}_segcut.mp4")
        if os.path.exists(final_audio) and os.path.exists(video_only):
            subprocess.run([
                'ffmpeg', '-y', '-i', video_only, '-i', final_audio,
                '-c:v', 'copy', '-c:a', 'copy',
                '-movflags', '+faststart', '-shortest', final_tmp
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        elif os.path.exists(video_only):
            shutil.move(video_only, final_tmp)

        # Cleanup temp files
        for f in audio_parts + [video_only, final_audio]:
            try:
                if f and os.path.exists(f):
                    os.remove(f)
            except:
                pass

        if not os.path.exists(final_tmp):
            job['status'] = 'error'
            job['message'] = 'Segment cut failed: output not created'
            return

        elapsed = time.time() - t_start
        avg_fps = frame_count / max(0.1, elapsed)
        file_mb = os.path.getsize(final_tmp) / (1024 * 1024)

        # ═══ SAVE ═══
        if save_to == 'drive':
            job['message'] = '📁 Saving to Google Drive...'
            job['progress'] = 95
            try:
                from google.colab import drive
                drive.mount('/content/drive', force_remount=False)
            except:
                pass
            drive_export_dir = f'/content/drive/MyDrive/{drive_folder}'
            os.makedirs(drive_export_dir, exist_ok=True)
            timestamp = int(time.time()) % 100000
            final_name = f"{base}_segcut_{timestamp}.mp4"
            drive_path = os.path.join(drive_export_dir, final_name)
            shutil.copy2(final_tmp, drive_path)
            try:
                os.remove(final_tmp)
            except:
                pass
            job['status'] = 'done'
            job['progress'] = 100
            job['message'] = f'✅ Segment cut → Drive/{drive_folder}/{final_name}'
            job['output'] = {
                'path': drive_path, 'drive_folder': drive_folder,
                'filename': final_name, 'size_mb': round(file_mb, 1),
                'segments_kept': len(segments), 'frames': frame_count,
                'encoder': encoder, 'hw_type': hw_type,
                'fps': round(avg_fps, 1), 'duration': round(total_keep_dur, 1),
                'save_to': 'drive',
            }
        else:
            job['status'] = 'done'
            job['progress'] = 100
            job['message'] = f'✅ Segment cut ready ({file_mb:.1f}MB)'
            job['output'] = {
                'path': final_tmp, 'size_mb': round(file_mb, 1),
                'segments_kept': len(segments), 'frames': frame_count,
                'encoder': encoder, 'hw_type': hw_type,
                'fps': round(avg_fps, 1), 'duration': round(total_keep_dur, 1),
                'save_to': 'local',
            }

        print(f"[SEGMENT-EXPORT] ✅ {len(segments)} segs, {frame_count} frames, {elapsed:.1f}s")

    except Exception as e:
        import traceback
        traceback.print_exc()
        job['status'] = 'error'
        job['message'] = f'Segment export error: {str(e)}'
    finally:
        try:
            if 'cap' in locals() and cap is not None:
                cap.release()
        except Exception:
            pass
        try:
            if 'ffmpeg_proc' in locals() and ffmpeg_proc is not None:
                if ffmpeg_proc.stdin and not ffmpeg_proc.stdin.closed:
                    ffmpeg_proc.stdin.close()
                ffmpeg_proc.kill()
        except Exception:
            pass
