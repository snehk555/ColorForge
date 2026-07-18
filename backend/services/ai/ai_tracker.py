"""
═══════════════════════════════════════════════════════
AI TRACKER — Standalone DynamicMode Subject Tracker
═══════════════════════════════════════════════════════
YOLO26-Seg + ByteTrackLite (persistent ID tracking)
Zero dependency on Smartautoreframev5

Features:
  - All YOLO26-Seg models: nano / small / medium / large
  - Class filter: track person, car, dog, any COCO class
  - Aspect ratio lock: crop box stays in user's ratio, clamped to bounds
  - Seg mask edge correction for tighter crop framing
  - Anti-jitter: dead zone filter removes micro-movements
  - ByteTrackLite persistent ID (3-pass association)
  - State machine: TRACKING / PREDICT_ONLY / AUTO_PAUSED
  - Adaptive detect interval (user-configurable)
  - Scene cut detection (auto-reset on cuts)
  - Background thread tracking with live status polling
  - Incremental keyframe save on cancel
  - GPU auto-detect with CPU fallback
═══════════════════════════════════════════════════════
"""

import cv2
import numpy as np
import os
import time
import subprocess
import gc
import requests
import base64
from threading import Thread
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
from collections import deque
from enum import Enum


# ═══════════════════════════════════════
# MODEL REGISTRY
# ═══════════════════════════════════════
MODEL_REGISTRY = {
    'nano-seg':   {'file': 'yolo26n-seg.pt', 'desc': '⚡ Fastest + Masks (~60MB)'},
    'small-seg':  {'file': 'yolo26s-seg.pt', 'desc': 'Balanced + Masks (~100MB)'},
    'medium-seg': {'file': 'yolo26m-seg.pt', 'desc': 'Great accuracy + Masks (~200MB)'},
    'large-seg':  {'file': 'yolo26l-seg.pt', 'desc': '🏆 Best quality + Masks (~400MB)'},
    'xlarge-seg': {'file': 'yolo26x-seg.pt', 'desc': '💎 Maximum accuracy + Masks (~700MB)'},
    # Non-seg fallbacks
    'nano':       {'file': 'yolo26n.pt',     'desc': '⚡ Fastest, no masks (~50MB)'},
    'small':      {'file': 'yolo26s.pt',     'desc': 'Balanced, no masks (~80MB)'},
}


def get_available_models():
    """Return list of models with availability status."""
    models = []
    for name, info in MODEL_REGISTRY.items():
        path = _find_existing_model(name)
        models.append({
            'name': name,
            'file': info['file'],
            'desc': info['desc'],
            'available': path is not None,
            'is_seg': '-seg' in name,
        })
    return models


def _find_existing_model(model_name='nano-seg'):
    """Find model file across known locations. Returns path or None (does NOT auto-download)."""
    entry = MODEL_REGISTRY.get(model_name, MODEL_REGISTRY['nano-seg'])
    filename = entry['file']
    
    script_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(script_dir, 'models', filename),
        os.path.join(script_dir, filename),
        os.path.join(script_dir, '..', 'VisualCrop_Prototype', 'Models', filename),
        os.path.join(script_dir, '..', 'Smartautoreframev5', filename),
        os.path.join(script_dir, '..', 'Weights', filename),
    ]
    for c in candidates:
        if os.path.exists(c):
            return os.path.abspath(c)
    return None


def _get_models_dir():
    """Return the DynamicMode/models/ directory, creating it if needed."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    models_dir = os.path.join(script_dir, 'models')
    os.makedirs(models_dir, exist_ok=True)
    return models_dir


# ═══════════════════════════════════════
# MODEL MANAGER (lazy load, GPU auto-detect)
# ═══════════════════════════════════════
class ModelManager:
    """Lazy YOLO model loader with GPU auto-detection."""
    
    def __init__(self):
        self._model = None
        self._model_name = None
        self._model_path = None
        self._device = None
    
    def get_model(self, model_name='nano-seg'):
        """Load model (reuses if same model already loaded)."""
        if self._model is not None and self._model_name == model_name:
            return self._model
        
        # Unload previous
        self._unload()
        
        try:
            from ultralytics import YOLO
        except ImportError:
            raise ImportError("ultralytics not installed. Run: pip install ultralytics")
        
        entry = MODEL_REGISTRY.get(model_name, MODEL_REGISTRY['nano-seg'])
        filename = entry['file']  # e.g. 'yolo26n-seg.pt'
        
        # Step 1: Check if model already exists locally anywhere
        existing_path = _find_existing_model(model_name)
        
        if existing_path:
            # Model found locally — load it directly from disk (no download)
            print(f"[AI-TRACKER] 📂 Loading existing YOLO26 model: {existing_path}")
            self._model = YOLO(existing_path)
            self._model_path = existing_path
        else:
            # Model NOT found — auto-download via Ultralytics by passing just the filename
            # IMPORTANT: YOLO('yolo26n-seg.pt') auto-downloads from Ultralytics hub
            #            YOLO('C:/full/path/yolo26n-seg.pt') does NOT auto-download!
            print(f"[AI-TRACKER] 📥 Model not found locally. Downloading YOLO26: {filename}")
            self._model = YOLO(filename)
            
            # Move downloaded file from CWD to DynamicMode/models/ folder
            models_dir = _get_models_dir()
            target_path = os.path.join(models_dir, filename)
            cwd_path = os.path.join(os.getcwd(), filename)
            
            if os.path.exists(cwd_path) and os.path.abspath(cwd_path) != os.path.abspath(target_path):
                try:
                    import shutil
                    shutil.move(cwd_path, target_path)
                    print(f"[AI-TRACKER] 📦 Saved model to: {target_path}")
                except Exception:
                    print(f"[AI-TRACKER] ⚠️ Could not move model to {target_path}")
            self._model_path = target_path if os.path.exists(target_path) else cwd_path
        
        self._model_name = model_name
        
        # GPU auto-detect
        try:
            import torch
            if torch.cuda.is_available():
                self._model.to('cuda')
                self._device = 'cuda'
                print(f"[AI-TRACKER] ✅ {model_name} loaded on CUDA GPU")
            else:
                self._device = 'cpu'
                print(f"[AI-TRACKER] ✅ {model_name} loaded on CPU")
        except ImportError:
            self._device = 'cpu'
            print(f"[AI-TRACKER] ✅ {model_name} loaded (CPU mode)")
        
        return self._model
    
    def _unload(self):
        if self._model is not None:
            try:
                self._model.cpu()
            except Exception:
                pass
            del self._model
            self._model = None
            self._model_name = None
            self._model_path = None
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass
            gc.collect()
    
    @property
    def device(self):
        return self._device or 'cpu'
    
    @property
    def is_seg(self):
        return self._model_name and '-seg' in self._model_name


# Global model manager (shared across requests)
_model_manager = ModelManager()


# ═══════════════════════════════════════
# BYTETRACKLITE (from V5 — pure numpy)
# ═══════════════════════════════════════
@dataclass
class Track:
    """Represents a tracked object."""
    id: int
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2
    center: Tuple[float, float]
    confidence: float
    age: int = 0
    hits: int = 1
    time_since_update: int = 0
    velocity: Tuple[float, float] = field(default_factory=lambda: (0.0, 0.0))
    features: Optional[np.ndarray] = None
    is_active: bool = True


class ByteTrackLite:
    """
    ByteTrack persistent ID tracker.
    3-pass association: high-conf → low-conf → lost recovery.
    Pure numpy — zero external dependencies.
    """
    
    def __init__(self, track_thresh=0.4, match_thresh=0.75,
                 track_buffer=90, min_box_area=100):
        self.track_thresh = track_thresh
        self.match_thresh = match_thresh
        self.track_buffer = track_buffer
        self.min_box_area = min_box_area
        self.tracks: List[Track] = []
        self.lost_tracks: List[Track] = []
        self.next_id = 1
        self.frame_count = 0
    
    def update(self, detections: List[Dict]) -> List[Track]:
        """Update tracks with new detections. Returns active tracks."""
        self.frame_count += 1
        
        for lt in self.lost_tracks:
            lt.time_since_update += 1
        self._predict_lost_positions()
        
        if not detections:
            for t in self.tracks:
                t.time_since_update += 1
                if t.time_since_update >= self.track_buffer:
                    t.is_active = False
                    if not any(lt.id == t.id for lt in self.lost_tracks):
                        self.lost_tracks.append(t)
            self.tracks = [t for t in self.tracks if t.is_active]
            self._remove_old_tracks()
            return self.tracks
        
        high_dets = [d for d in detections if d['confidence'] >= self.track_thresh]
        low_dets = [d for d in detections if d['confidence'] < self.track_thresh]
        
        # Pass 1: high confidence ↔ active tracks
        matched, unmatched_t, unmatched_d = self._associate(
            self.tracks, high_dets, self.match_thresh)
        for ti, di in matched:
            self._update_track(self.tracks[ti], high_dets[di])
        
        # Pass 2: remaining tracks ↔ low confidence
        remaining = [self.tracks[i] for i in unmatched_t]
        matched_low, unmatched_t2, _ = self._associate(
            remaining, low_dets, self.match_thresh * 0.8)
        for ti, di in matched_low:
            self._update_track(remaining[ti], low_dets[di])
        
        # Pass 3: lost tracks ↔ unmatched high confidence
        unmatched_high = [high_dets[i] for i in unmatched_d]
        matched_lost, _, remaining_d = self._associate(
            self.lost_tracks, unmatched_high, self.match_thresh * 0.7)
        for ti, di in matched_lost:
            t = self.lost_tracks[ti]
            self._update_track(t, unmatched_high[di])
            t.is_active = True
            self.tracks.append(t)
        
        matched_lost_idx = set(t[0] for t in matched_lost)
        self.lost_tracks = [t for i, t in enumerate(self.lost_tracks) if i not in matched_lost_idx]
        
        # New tracks for remaining detections
        for di in remaining_d:
            det = unmatched_high[di]
            if det.get('width', 0) * det.get('height', 0) >= self.min_box_area:
                self._create_track(det)
        
        # Move unmatched to lost
        for ti in unmatched_t2:
            t = remaining[ti]
            t.is_active = False
            t.time_since_update += 1
            if not any(lt.id == t.id for lt in self.lost_tracks):
                self.lost_tracks.append(t)
        
        self.tracks = [t for t in self.tracks if t.is_active]
        self._remove_old_tracks()
        return self.tracks
    
    def _associate(self, tracks, detections, thresh):
        if not tracks or not detections:
            return [], list(range(len(tracks))), list(range(len(detections)))
        
        iou_matrix = np.zeros((len(tracks), len(detections)))
        for ti, t in enumerate(tracks):
            for di, d in enumerate(detections):
                iou_matrix[ti, di] = self._iou(t.bbox, d['bbox'])
        
        matched, u_tracks, u_dets = [], list(range(len(tracks))), list(range(len(detections)))
        while u_tracks and u_dets:
            best_iou, best_pair = 0, None
            for ti in u_tracks:
                for di in u_dets:
                    if iou_matrix[ti, di] > best_iou:
                        best_iou = iou_matrix[ti, di]
                        best_pair = (ti, di)
            if best_iou < thresh or best_pair is None:
                break
            matched.append(best_pair)
            u_tracks.remove(best_pair[0])
            u_dets.remove(best_pair[1])
        return matched, u_tracks, u_dets
    
    @staticmethod
    def _iou(b1, b2):
        x1, y1 = max(b1[0], b2[0]), max(b1[1], b2[1])
        x2, y2 = min(b1[2], b2[2]), min(b1[3], b2[3])
        inter = max(0, x2 - x1) * max(0, y2 - y1)
        a1 = (b1[2] - b1[0]) * (b1[3] - b1[1])
        a2 = (b2[2] - b2[0]) * (b2[3] - b2[1])
        union = a1 + a2 - inter
        return inter / union if union > 0 else 0
    
    def _update_track(self, track, det):
        old_c = track.center
        new_c = (det['center_x'], det['center_y'])
        track.velocity = (
            0.7 * track.velocity[0] + 0.3 * (new_c[0] - old_c[0]),
            0.7 * track.velocity[1] + 0.3 * (new_c[1] - old_c[1]))
        track.bbox = det['bbox']
        track.center = new_c
        track.confidence = det['confidence']
        track.age += 1
        track.hits += 1
        track.time_since_update = 0
        track.is_active = True
    
    def _create_track(self, det):
        self.tracks.append(Track(
            id=self.next_id, bbox=det['bbox'],
            center=(det['center_x'], det['center_y']),
            confidence=det['confidence']))
        self.next_id += 1
    
    def _predict_lost_positions(self):
        for t in self.lost_tracks:
            vx, vy = t.velocity
            if abs(vx) > 0.1 or abs(vy) > 0.1:
                cx, cy = t.center
                t.center = (cx + vx, cy + vy)
                x1, y1, x2, y2 = t.bbox
                t.bbox = (int(x1 + vx), int(y1 + vy), int(x2 + vx), int(y2 + vy))
                t.velocity = (vx * 0.9, vy * 0.9)
    
    def _remove_old_tracks(self):
        self.lost_tracks = [t for t in self.lost_tracks if t.time_since_update < self.track_buffer]


# ═══════════════════════════════════════
# SMOOTH CAMERA LITE (ported from V5)
# ═══════════════════════════════════════
class KalmanFilter1D:
    """1D Kalman Filter for smooth predictive tracking."""
    
    def __init__(self, process_noise=0.02, measurement_noise=0.1):
        self.x = 0.0
        self.v = 0.0
        self.P = 1.0
        self.Q = process_noise
        self.R = measurement_noise
        self.initialized = False
    
    def update(self, measurement):
        if not self.initialized:
            self.x = measurement
            self.initialized = True
            return self.x
        x_pred = self.x + self.v
        P_pred = self.P + self.Q
        K = P_pred / (P_pred + self.R)
        innovation = measurement - x_pred
        self.x = x_pred + K * innovation
        self.v = self.v + 0.1 * innovation
        self.P = (1 - K) * P_pred
        return self.x
    
    def reset(self, value):
        self.x = value
        self.v = 0.0
        self.P = 1.0
        self.initialized = True


class SmoothCameraLite:
    """
    Lightweight smooth camera controller (ported from Smartautoreframev5).
    Kalman + detection averaging + velocity clamp + dead zone + warmup.
    Smooths ALL 4 box dimensions: x, y, w, h.
    """
    
    def __init__(self, dead_zone=4, max_velocity=8.0, smoothing=0.025,
                 history_size=5, warmup_frames=15):
        self.dead_zone = dead_zone
        self.max_velocity = max_velocity
        self.smoothing = smoothing
        self.warmup_frames = warmup_frames
        
        # Detection averaging (x, y, w, h)
        self.history_x = deque(maxlen=history_size)
        self.history_y = deque(maxlen=history_size)
        self.history_w = deque(maxlen=history_size)
        self.history_h = deque(maxlen=history_size)
        
        # Kalman filters for x, y, w, h
        pn = smoothing * 0.5
        self.kalman_x = KalmanFilter1D(process_noise=pn, measurement_noise=0.1)
        self.kalman_y = KalmanFilter1D(process_noise=pn, measurement_noise=0.1)
        self.kalman_w = KalmanFilter1D(process_noise=pn * 0.3, measurement_noise=0.15)
        self.kalman_h = KalmanFilter1D(process_noise=pn * 0.3, measurement_noise=0.15)
        
        # Camera state
        self.cam_x = None
        self.cam_y = None
        self.cam_w = None
        self.cam_h = None
        self.vel_x = 0.0
        self.vel_y = 0.0
        self.vel_w = 0.0
        self.vel_h = 0.0
        self.frame_count = 0
        self.initialized = False
    
    def update(self, raw_x, raw_y, is_scene_cut=False, raw_w=None, raw_h=None):
        """
        Feed raw target position + optional size, returns smoothed (x, y, w, h).
        If raw_w/raw_h are None, only x,y are smoothed (backward compatible).
        """
        self.frame_count += 1
        smooth_size = raw_w is not None and raw_h is not None
        
        # Add to history for averaging
        self.history_x.append(raw_x)
        self.history_y.append(raw_y)
        avg_x = sum(self.history_x) / len(self.history_x)
        avg_y = sum(self.history_y) / len(self.history_y)
        
        avg_w = raw_w
        avg_h = raw_h
        if smooth_size:
            self.history_w.append(raw_w)
            self.history_h.append(raw_h)
            avg_w = sum(self.history_w) / len(self.history_w)
            avg_h = sum(self.history_h) / len(self.history_h)
        
        # First frame — snap instantly
        if not self.initialized:
            self.cam_x = avg_x
            self.cam_y = avg_y
            self.kalman_x.reset(avg_x)
            self.kalman_y.reset(avg_y)
            self.vel_x = 0.0
            self.vel_y = 0.0
            if smooth_size:
                self.cam_w = avg_w
                self.cam_h = avg_h
                self.kalman_w.reset(avg_w)
                self.kalman_h.reset(avg_h)
                self.vel_w = 0.0
                self.vel_h = 0.0
            self.initialized = True
            if smooth_size:
                return self.cam_x, self.cam_y, self.cam_w, self.cam_h
            return self.cam_x, self.cam_y
        
        # Scene cut — instant reset
        if is_scene_cut:
            self.kalman_x.reset(avg_x)
            self.kalman_y.reset(avg_y)
            self.cam_x = avg_x
            self.cam_y = avg_y
            self.vel_x = 0.0
            self.vel_y = 0.0
            self.history_x.clear()
            self.history_y.clear()
            if smooth_size:
                self.kalman_w.reset(avg_w)
                self.kalman_h.reset(avg_h)
                self.cam_w = avg_w
                self.cam_h = avg_h
                self.vel_w = 0.0
                self.vel_h = 0.0
                self.history_w.clear()
                self.history_h.clear()
                return self.cam_x, self.cam_y, self.cam_w, self.cam_h
            return self.cam_x, self.cam_y
        
        # Warmup — gentle movement in first few frames
        if self.frame_count < self.warmup_frames:
            warmup_factor = 0.15
            self.cam_x += (avg_x - self.cam_x) * warmup_factor
            self.cam_y += (avg_y - self.cam_y) * warmup_factor
            if smooth_size:
                self.cam_w += (avg_w - self.cam_w) * warmup_factor
                self.cam_h += (avg_h - self.cam_h) * warmup_factor
                return round(self.cam_x), round(self.cam_y), round(self.cam_w), round(self.cam_h)
            return round(self.cam_x), round(self.cam_y)
        
        # Normal smooth tracking
        self.cam_x, self.vel_x = self._smooth_axis(
            self.cam_x, avg_x, self.vel_x, self.kalman_x)
        self.cam_y, self.vel_y = self._smooth_axis(
            self.cam_y, avg_y, self.vel_y, self.kalman_y)
        
        if smooth_size:
            # Size smoothing uses tighter velocity (max_vel * 0.5) for stability
            self.cam_w, self.vel_w = self._smooth_axis(
                self.cam_w, avg_w, self.vel_w, self.kalman_w,
                max_vel_override=self.max_velocity * 0.5)
            self.cam_h, self.vel_h = self._smooth_axis(
                self.cam_h, avg_h, self.vel_h, self.kalman_h,
                max_vel_override=self.max_velocity * 0.5)
            return round(self.cam_x), round(self.cam_y), round(self.cam_w), round(self.cam_h)
        
        return round(self.cam_x), round(self.cam_y)
    
    def _smooth_axis(self, current, target, velocity, kalman, max_vel_override=None):
        delta = target - current
        max_vel = max_vel_override if max_vel_override else self.max_velocity
        
        # Dead zone — ignore micro-movements
        if abs(delta) <= self.dead_zone:
            velocity *= 0.9
            return current, velocity
        
        # Ease-out-cubic factor based on distance
        progress = min(1.0, abs(delta) / 200.0)
        ease = 1 - (1 - progress) ** 3  # ease_out_cubic
        
        # Desired velocity with easing
        desired_vel = delta * self.smoothing * (0.5 + ease * 0.5)
        
        # Clamp velocity
        desired_vel = max(-max_vel, min(max_vel, desired_vel))
        
        # Smooth velocity transition (momentum)
        velocity = velocity * 0.7 + desired_vel * 0.3
        
        # Apply with Kalman prediction
        look_ahead = velocity * 1.5
        new_pos = current + velocity
        smoothed = kalman.update(new_pos + look_ahead)
        
        return smoothed, velocity
    
    def reset(self):
        self.cam_x = None
        self.cam_y = None
        self.cam_w = None
        self.cam_h = None
        self.vel_x = 0.0
        self.vel_y = 0.0
        self.vel_w = 0.0
        self.vel_h = 0.0
        self.frame_count = 0
        self.initialized = False
        self.history_x.clear()
        self.history_y.clear()
        self.history_w.clear()
        self.history_h.clear()
        pn = self.smoothing * 0.5
        self.kalman_x = KalmanFilter1D(process_noise=pn, measurement_noise=0.1)
        self.kalman_y = KalmanFilter1D(process_noise=pn, measurement_noise=0.1)
        self.kalman_w = KalmanFilter1D(process_noise=pn * 0.3, measurement_noise=0.15)
        self.kalman_h = KalmanFilter1D(process_noise=pn * 0.3, measurement_noise=0.15)


# ═══════════════════════════════════════
# VIDEO INFO HELPER
# ═══════════════════════════════════════
def _get_video_info(video_path):
    """Get video dimensions and FPS via ffprobe."""
    try:
        out = subprocess.check_output([
            'ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height,r_frame_rate',
            '-of', 'csv=s=,:p=0', video_path
        ], universal_newlines=True).strip()
        parts = out.split(',')
        w, h = int(parts[0]), int(parts[1])
        fps_str = parts[2] if len(parts) > 2 else '30'
        if '/' in fps_str:
            n, d = fps_str.split('/')
            fps = float(n) / float(d) if float(d) > 0 else 30.0
        else:
            fps = float(fps_str)
        return {'width': w, 'height': h, 'fps': fps}
    except Exception:
        # Fallback via OpenCV
        cap = cv2.VideoCapture(video_path)
        info = {
            'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            'fps': cap.get(cv2.CAP_PROP_FPS) or 30.0
        }
        cap.release()
        return info


# ═══════════════════════════════════════
# AI SUBJECT TRACKER (main engine)
# ═══════════════════════════════════════
class TrackerState(Enum):
    TRACKING = 'tracking'
    PREDICT_ONLY = 'predict_only'
    AUTO_PAUSED = 'auto_paused'


class AISubjectTracker:
    """
    YOLO-Seg + ByteTrackLite subject tracker.
    
    Tracks a target subject across video frames, generates keyframes
    for the DynamicMode crop pipeline.
    """
    
    def __init__(self, config=None, model_name='nano-seg'):
        self.config = config or {}
        self.model_name = model_name
        
        # User-configurable params (all from config, no hardcodes)
        self.detect_interval = int(self.config.get('detect_interval', 5))
        self.kf_interval_sec = float(self.config.get('keyframe_interval_sec', 1.0))
        self.person_conf = float(self.config.get('person_confidence', 0.35))
        self.predict_only_frames = int(self.config.get('predict_only_threshold', 30))
        self.auto_pause_frames = int(self.config.get('auto_pause_threshold', 150))
        self.edge_correction = bool(self.config.get('edge_correction', True))
        self.scene_cut_threshold = float(self.config.get('scene_cut_threshold', 50.0))
        
        # Remote GPU API settings
        self.use_remote = bool(self.config.get('use_remote', False))
        self.remote_url = self.config.get('remote_url', '').strip()
        if self.remote_url and not self.remote_url.endswith('/'):
            self.remote_url += '/'
        
        # Class filter: list of COCO class IDs to track (user-selected)
        # Default [0] = person only. Empty list [] = track all classes
        raw_classes = self.config.get('class_ids', [0])
        if isinstance(raw_classes, str):
            raw_classes = [int(x.strip()) for x in raw_classes.split(',') if x.strip()]
        self.class_ids = [int(c) for c in raw_classes] if raw_classes else []
        
        # Anti-jitter: dead zone in pixels (canvas space)
        # If box moves less than this, ignore the movement
        self.anti_jitter = float(self.config.get('anti_jitter', 0))
        self._last_stable_box = None  # last emitted box (canvas coords)
        
        # Aspect ratio lock
        self.aspect_lock = bool(self.config.get('aspect_lock', True))
        self.crop_box_size = None  # (w, h) in canvas coords — set from init_bbox
        
        # ByteTrackLite
        self.byte_tracker = ByteTrackLite(
            track_thresh=self.person_conf,
            match_thresh=float(self.config.get('match_thresh', 0.75)),
            track_buffer=int(self.config.get('track_buffer', 90)),
            min_box_area=int(self.config.get('min_box_area', 100)),
        )
        
        # SmoothCameraLite — Kalman + averaging + velocity clamp + dead zone
        self.smooth_camera = SmoothCameraLite(
            dead_zone=max(self.anti_jitter, 4),  # at least 4px dead zone
            max_velocity=float(self.config.get('smooth_max_velocity', 8.0)),
            smoothing=float(self.config.get('smooth_factor', 0.025)),
            history_size=int(self.config.get('smooth_history', 5)),
            warmup_frames=int(self.config.get('smooth_warmup_frames', 15)),
        )
        
        # State
        self.state = TrackerState.TRACKING
        self.locked_track_id = None
        self.frames_without_target = 0
        self.keyframes = []
        self.ai_calls = 0
        self.frame_count = 0
        self.confidence_window = deque(maxlen=10)
        
        # Scene cut detection
        self._prev_gray = None
        
        # Last known good box (for non-aspect-lock fallback)
        self._last_known_box = None
    
    def process_frame(self, frame, frame_time, scale_x, scale_y, init_bbox_vid=None):
        """
        Process a single video frame.
        
        Args:
            frame: BGR numpy array
            frame_time: timestamp in seconds
            scale_x, scale_y: video-to-canvas scale factors
            init_bbox_vid: (x1,y1,x2,y2) in video coords for initial lock
        
        Returns:
            dict with 'box' (canvas coords), 'confidence', 'source', 'state'
            or None if no tracking data
        """
        self.frame_count += 1
        
        # Scene cut detection
        is_scene_cut = self._detect_scene_cut(frame)
        if is_scene_cut:
            self.byte_tracker.tracks.clear()
            self.byte_tracker.lost_tracks.clear()
            self.locked_track_id = None
            self.frames_without_target = 0
            self.state = TrackerState.TRACKING
            self.smooth_camera.reset()
        
        is_detect_frame = (self.frame_count % self.detect_interval == 0) or \
                          (self.frame_count <= 3) or \
                          (self.state == TrackerState.PREDICT_ONLY)
        
        target_bbox_vid = None
        target_conf = 0.0
        source = 'predict'
        seg_mask = None
        
        if is_detect_frame:
            # Run YOLO-Seg
            target_bbox_vid, target_conf, seg_mask = self._run_detection(
                frame, init_bbox_vid)
            source = 'ai'
        
        if target_bbox_vid is None and self.locked_track_id is not None:
            # Use ByteTrackLite prediction
            for t in self.byte_tracker.tracks + self.byte_tracker.lost_tracks:
                if t.id == self.locked_track_id and t.is_active:
                    target_bbox_vid = t.bbox
                    target_conf = t.confidence * 0.8  # decay confidence
                    source = 'predict'
                    break
        
        if target_bbox_vid is not None:
            # Apply seg mask edge correction
            if self.edge_correction and seg_mask is not None and source == 'ai':
                corrected = self._apply_seg_correction(target_bbox_vid, seg_mask)
                if corrected:
                    target_bbox_vid = corrected
            
            self.frames_without_target = 0
            self.state = TrackerState.TRACKING
            self.confidence_window.append(target_conf)
            
            # Convert person center to canvas coords
            x1, y1, x2, y2 = target_bbox_vid
            person_cx = (x1 + x2) / 2 / scale_x
            person_cy = (y1 + y2) / 2 / scale_y
            
            # Aspect ratio lock: position user's crop box centered on person
            if self.aspect_lock and self.crop_box_size:
                cw, ch = self.crop_box_size
                # Raw box centered on person, SAME size as user's crop box
                raw_bx = person_cx - cw / 2
                raw_by = person_cy - ch / 2
                
                # ═══ SMOOTH CAMERA ═══
                # Feed raw center to SmoothCameraLite for Kalman+averaging
                smooth_x, smooth_y = self.smooth_camera.update(
                    raw_bx, raw_by, is_scene_cut=is_scene_cut)
                
                bx = round(smooth_x)
                by = round(smooth_y)
                
                # Clamp to video/canvas bounds
                pw = getattr(self, '_player_w', 9999)
                ph = getattr(self, '_player_h', 9999)
                bx = max(0, min(bx, pw - cw))
                by = max(0, min(by, ph - ch))
                
                box_canvas = {'x': bx, 'y': by, 'w': cw, 'h': ch}
            else:
                # No aspect lock — use person's full bounding box
                raw_bx = x1 / scale_x
                raw_by = y1 / scale_y
                raw_bw = round((x2 - x1) / scale_x)
                raw_bh = round((y2 - y1) / scale_y)
                
                # Smooth ALL 4 dimensions: x, y, w, h
                smooth_x, smooth_y, smooth_w, smooth_h = self.smooth_camera.update(
                    raw_bx, raw_by, is_scene_cut=is_scene_cut,
                    raw_w=raw_bw, raw_h=raw_bh)
                
                box_canvas = {
                    'x': round(smooth_x),
                    'y': round(smooth_y),
                    'w': max(20, round(smooth_w)),
                    'h': max(20, round(smooth_h)),
                }
            
            self._last_known_box = box_canvas  # Save for fallback
            return {
                'box': box_canvas,
                'confidence': round(target_conf, 3),
                'source': source,
                'state': self.state.value,
            }
        else:
            # Target not found
            self.frames_without_target += 1
            
            if self.frames_without_target >= self.auto_pause_frames:
                self.state = TrackerState.AUTO_PAUSED
            elif self.frames_without_target >= self.predict_only_frames:
                self.state = TrackerState.PREDICT_ONLY
            
            # ═══ FALLBACK: hold last position → drift to center ═══
            # Instead of returning None (which stops keyframe generation),
            # return a fallback box so tracking continues with smooth output.
            # When target is re-found, SmoothCameraLite snaps back naturally.
            if self.smooth_camera.initialized and self.crop_box_size:
                cw, ch = self.crop_box_size
                pw = getattr(self, '_player_w', 640)
                ph = getattr(self, '_player_h', 360)
                
                # Canvas center position
                center_x = (pw - cw) / 2
                center_y = (ph - ch) / 2
                
                # Drift factor: slowly move toward center
                # 0.005 per frame ≈ ~1s to drift halfway at 30fps
                drift = min(1.0, self.frames_without_target * 0.005)
                
                # Blend last known position with center
                fallback_x = self.smooth_camera.cam_x + (center_x - self.smooth_camera.cam_x) * drift
                fallback_y = self.smooth_camera.cam_y + (center_y - self.smooth_camera.cam_y) * drift
                
                # Clamp to canvas bounds
                bx = max(0, min(round(fallback_x), pw - cw))
                by = max(0, min(round(fallback_y), ph - ch))
                
                # Confidence decays as target stays lost
                lost_conf = max(0.05, 0.5 - self.frames_without_target * 0.01)
                
                return {
                    'box': {'x': bx, 'y': by, 'w': cw, 'h': ch},
                    'confidence': round(lost_conf, 3),
                    'source': 'fallback',
                    'state': self.state.value,
                }
            
            # Non-aspect-lock fallback: use _last_known_box if available
            if self._last_known_box:
                lost_conf = max(0.05, 0.5 - self.frames_without_target * 0.01)
                return {
                    'box': dict(self._last_known_box),
                    'confidence': round(lost_conf, 3),
                    'source': 'fallback',
                    'state': self.state.value,
                }
            
            return None
    
    def _run_detection(self, frame, init_bbox_vid=None):
        """Run YOLO on frame (Remote API or Local Fallback)."""
        self.ai_calls += 1
        
        # --- 1. REMOTE GPU MODE ---
        if self.use_remote and self.remote_url:
            try:
                # Downscale to 640px max (YOLO natively uses 640px — no accuracy loss!)
                h, w = frame.shape[:2]
                max_dim = 640
                if max(h, w) > max_dim:
                    scale = max_dim / max(h, w)
                    send_frame = cv2.resize(frame, (int(w * scale), int(h * scale)),
                                            interpolation=cv2.INTER_AREA)
                    # Store scale factors so we can map detections back to original coords
                    inv_scale_x = w / send_frame.shape[1]
                    inv_scale_y = h / send_frame.shape[0]
                else:
                    send_frame = frame
                    inv_scale_x = 1.0
                    inv_scale_y = 1.0
                
                # Compress to JPEG (Quality 65% — small payload, fast upload)
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 65]
                result, encimg = cv2.imencode('.jpg', send_frame, encode_param)
                if result:
                    b64_img = base64.b64encode(encimg).decode('utf-8')
                    payload = {
                        "image": b64_img,
                        "class_ids": self.class_ids,
                        "conf": self.person_conf,
                        "model_name": self.model_name
                    }
                    # Localtunnel requires this header to bypass the "Click to Continue" screen for APIs
                    headers = {
                        "Bypass-Tunnel-Reminder": "true",
                        "User-Agent": "FrameRiot-Client"
                    }
                    base_url = self.remote_url.rstrip('/')
                    req_url = f"{base_url}/api/track-frame"
                    
                    # 15s timeout to allow first-time model downloads (like 88MB large models)
                    resp = requests.post(req_url, json=payload, headers=headers, timeout=15.0)
                    if resp.status_code == 200:
                        data = resp.json()
                        if data.get('success') and data.get('box'):
                            # API returns [x, y, w, h] in downscaled coords — scale back to original
                            bx, by, bw, bh = data['box']
                            bx *= inv_scale_x
                            by *= inv_scale_y
                            bw *= inv_scale_x
                            bh *= inv_scale_y
                            remote_bbox = (bx, by, bx + bw, by + bh)
                            remote_conf = float(data.get('confidence', 0.5))
                            
                            # Fake single detection format to bypass tracker
                            detections = [{
                                'bbox': remote_bbox,
                                'confidence': remote_conf,
                                'center_x': bx + bw/2, 
                                'center_y': by + bh/2,
                                'width': bw, 
                                'height': bh,
                                'det_idx': 0
                            }]
                            # Update tracker to keep ID persistent
                            active_tracks = self.byte_tracker.update(detections)
                            
                            if active_tracks:
                                if self.locked_track_id is None:
                                    self.locked_track_id = active_tracks[0].id
                                
                                # Find target among active tracks
                                for t in active_tracks:
                                    if t.id == self.locked_track_id:
                                        return t.bbox, t.confidence, None
                                        
                            # If we made it here but couldn't lock, just return the raw box
                            return remote_bbox, remote_conf, None
                            
            except Exception as e:
                print(f"[AI-TRACKER] ⚠️ Remote GPU failed, falling back to local CPU: {e}")
                import traceback
                traceback.print_exc()
                # Don't return, let code fall through to Local Mode!

        # --- 2. LOCAL FALLBACK MODE ---
        try:
            model = _model_manager.get_model(self.model_name)
        except Exception as e:
            print(f"[AI-TRACKER] ❌ Local Model load error: {e}")
            return None, 0, None
        
        try:
            device = _model_manager.device
            results = model(frame, verbose=False, conf=self.person_conf, device=device)
            if not results or len(results) == 0:
                return None, 0, None
            
            result = results[0]
            boxes = result.boxes
            if boxes is None or len(boxes) == 0:
                self.byte_tracker.update([])
                return None, 0, None
            
            # Build detection list for ByteTrackLite
            detections = []
            for i, box in enumerate(boxes):
                cls = int(box.cls[0]) if box.cls is not None else -1
                # Class filter: skip if not in user's selected classes
                # Empty class_ids list = accept all classes
                if self.class_ids and cls not in self.class_ids:
                    continue
                conf = float(box.conf[0])
                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
                detections.append({
                    'bbox': (x1, y1, x2, y2),
                    'confidence': conf,
                    'center_x': cx, 'center_y': cy,
                    'width': x2 - x1, 'height': y2 - y1,
                    'det_idx': i,
                })
            
            if not detections:
                self.byte_tracker.update([])
                return None, 0, None
            
            # Update ByteTrackLite
            active_tracks = self.byte_tracker.update(detections)
            
            # Lock on target
            if self.locked_track_id is None and init_bbox_vid is not None:
                # First frame — find detection closest to init box
                best_iou, best_det, best_track_id = 0, None, None
                for det in detections:
                    iou = ByteTrackLite._iou(init_bbox_vid, det['bbox'])
                    if iou > best_iou:
                        best_iou = iou
                        best_det = det
                for t in active_tracks:
                    if best_det and ByteTrackLite._iou(t.bbox, best_det['bbox']) > 0.5:
                        best_track_id = t.id
                        break
                if best_track_id:
                    self.locked_track_id = best_track_id
                elif active_tracks:
                    # Fallback: lock on highest confidence track
                    best_t = max(active_tracks, key=lambda t: t.confidence)
                    self.locked_track_id = best_t.id
            
            # Find locked target in active tracks
            target_track = None
            for t in active_tracks:
                if t.id == self.locked_track_id:
                    target_track = t
                    break
            
            if target_track is None and active_tracks:
                # Target lost but detections exist — try re-lock strategies
                if self.locked_track_id is not None:
                    # Strategy 1: Check lost_tracks for same ID (brief occlusion)
                    for t in self.byte_tracker.lost_tracks:
                        if t.id == self.locked_track_id:
                            target_track = t
                            break
                    
                    # Strategy 2: Re-lock to best available track when target
                    # has been lost long enough (person reappeared with new ID)
                    if target_track is None and self.frames_without_target >= self.predict_only_frames:
                        # Pick highest confidence active track — after extended loss,
                        # any strong detection is better than staying lost.
                        best_track = max(active_tracks, key=lambda t: t.confidence)
                        if best_track.confidence >= self.person_conf * 0.5:
                            print(f"[AI-TRACKER] 🔄 Re-locked to track {best_track.id} "
                                  f"(was {self.locked_track_id}, lost {self.frames_without_target} frames)")
                            self.locked_track_id = best_track.id
                            target_track = best_track
            
            if target_track is None:
                return None, 0, None
            
            # Get seg mask if available
            seg_mask = None
            if hasattr(result, 'masks') and result.masks is not None:
                # Find the mask that matches our target
                for det in detections:
                    if ByteTrackLite._iou(target_track.bbox, det['bbox']) > 0.5:
                        idx = det['det_idx']
                        if idx < len(result.masks.data):
                            seg_mask = result.masks.data[idx].cpu().numpy()
                        break
            
            return target_track.bbox, target_track.confidence, seg_mask
        
        except Exception as e:
            print(f"[AI-TRACKER] ⚠️ Detection error: {e}")
            return None, 0, None
    
    def _apply_seg_correction(self, bbox, mask):
        """Use seg mask to tighten bounding box (edge correction)."""
        try:
            if mask is None or mask.size == 0:
                return None
            
            # Resize mask to match frame if needed
            binary = (mask > 0.5).astype(np.uint8)
            if binary.sum() < 50:
                return None
            
            # Find bounding rect of mask
            ys, xs = np.where(binary > 0)
            if len(xs) == 0:
                return None
            
            mx1, my1 = int(xs.min()), int(ys.min())
            mx2, my2 = int(xs.max()), int(ys.max())
            
            # Blend: 70% mask box + 30% YOLO box (don't trust mask 100%)
            bx1, by1, bx2, by2 = bbox
            alpha = 0.7
            nx1 = int(alpha * mx1 + (1 - alpha) * bx1)
            ny1 = int(alpha * my1 + (1 - alpha) * by1)
            nx2 = int(alpha * mx2 + (1 - alpha) * bx2)
            ny2 = int(alpha * my2 + (1 - alpha) * by2)
            
            # Sanity check
            if (nx2 - nx1) < 10 or (ny2 - ny1) < 10:
                return None
            
            return (nx1, ny1, nx2, ny2)
        except Exception:
            return None
    
    def _detect_scene_cut(self, frame):
        """Detect scene cut using frame difference."""
        try:
            gray = cv2.cvtColor(cv2.resize(frame, (160, 90)), cv2.COLOR_BGR2GRAY)
            if self._prev_gray is None:
                self._prev_gray = gray
                return False
            diff = cv2.absdiff(gray, self._prev_gray)
            mean_diff = float(np.mean(diff))
            self._prev_gray = gray
            return mean_diff > self.scene_cut_threshold
        except Exception:
            return False
    
    def should_generate_keyframe(self, frame_time):
        """Check if it's time for a new keyframe."""
        if not self.keyframes:
            return True
        last_kf_time = self.keyframes[-1]['time']
        return (frame_time - last_kf_time) >= self.kf_interval_sec
    
    def add_keyframe(self, frame_time, box_canvas, confidence, source):
        """Add a keyframe to the list."""
        self.keyframes.append({
            'time': round(frame_time, 3),
            'box': box_canvas,
            'confidence': round(confidence, 3),
            'source': source,
            'type': 'hold',
        })


# ═══════════════════════════════════════
# TRACKING JOB MANAGEMENT
# ═══════════════════════════════════════
_tracking_jobs = {}   # job_id → status dict
_live_boxes = {}      # job_id → latest live box
_stop_flags = {}      # job_id → bool


def get_tracking_status(job_id):
    """Get current status of a tracking job (for polling)."""
    job = _tracking_jobs.get(job_id)
    if not job:
        return {'status': 'not_found', 'message': f'Job {job_id} not found'}
    
    result = {
        'status': job['status'],
        'progress': job.get('progress', 0),
        'message': job.get('message', ''),
        'keyframes': job.get('keyframes', []),
        'stats': job.get('stats', {}),
        'warnings': job.get('warnings', []),
        'engine': 'yolo-seg',
    }
    
    live = _live_boxes.get(job_id)
    if live:
        result['live_box'] = live
        result['live_timestamp'] = live.get('timestamp', 0)
    
    return result


def cancel_tracking(job_id):
    """Cancel a running tracking job."""
    _stop_flags[job_id] = True
    return {'success': True, 'message': f'Cancel signal sent to {job_id}'}


def track_subject_async(job_id, video_path, start_time, end_time,
                        init_bbox, player_size, config=None,
                        model_name='nano-seg', **kwargs):
    """
    Start tracking in a background thread.
    
    init_bbox: {x, y, w, h} in canvas coordinates
    player_size: {w, h} of the canvas
    model_name: 'nano-seg', 'small-seg', 'medium-seg', 'large-seg'
    
    Results stored in _tracking_jobs[job_id].
    Live box updates in _live_boxes[job_id].
    """
    # Prevent memory leak: prune old jobs when dicts get too large
    if len(_tracking_jobs) > 50:
        keys_to_remove = list(_tracking_jobs.keys())[:-50]
        for k in keys_to_remove:
            _tracking_jobs.pop(k, None)
            _live_boxes.pop(k, None)
            _stop_flags.pop(k, None)

    _tracking_jobs[job_id] = {
        'status': 'running',
        'progress': 0,
        'message': f'Starting {model_name} tracker...',
        'keyframes': [],
        'warnings': [],
        'stats': {},
    }
    _stop_flags[job_id] = False
    _live_boxes[job_id] = None
    
    def _run():
        try:
            # Get video info
            info = _get_video_info(video_path)
            vid_w, vid_h = info['width'], info['height']
            fps = info['fps']
            
            # Scale factors: canvas → video
            scale_x = vid_w / player_size['w']
            scale_y = vid_h / player_size['h']
            
            # Convert init_bbox from canvas to video coords
            init_bbox_vid = (
                int(init_bbox['x'] * scale_x),
                int(init_bbox['y'] * scale_y),
                int((init_bbox['x'] + init_bbox['w']) * scale_x),
                int((init_bbox['y'] + init_bbox['h']) * scale_y),
            )
            
            # Open video using PyAV (frame-accurate) with OpenCV fallback
            from services.video.pyav_reader import open_video
            try:
                reader = open_video(video_path)
                fps = reader.fps or fps  # Use reader's FPS if available
            except Exception as open_err:
                _tracking_jobs[job_id]['status'] = 'error'
                _tracking_jobs[job_id]['message'] = f'Cannot open video: {open_err}'
                return
            
            # Create tracker
            tracker = AISubjectTracker(config=config or {}, model_name=model_name)
            # Set aspect ratio lock dimensions from user's initial crop box
            tracker.crop_box_size = (int(init_bbox['w']), int(init_bbox['h']))
            tracker._player_w = int(player_size['w'])
            tracker._player_h = int(player_size['h'])
            
            total_duration = end_time - start_time
            max_frames = int(total_duration * fps) + 1
            
            _tracking_jobs[job_id]['message'] = f'Loading {model_name}...'
            
            # Track elapsed time for FPS calculation
            _tracking_start_time = time.time()
            
            # Use PyAV's frame-accurate read_frames_in_range for precise A/V sync
            frame_idx = 0
            print(f"[AI-TRACKER] 🔄 Starting frame loop: {max_frames} frames from {start_time:.1f}s")
            for frame in reader.read_frames_in_range(start_time, max_frames):
                # Check cancel
                if _stop_flags.get(job_id, False):
                    reader.release()
                    _tracking_jobs[job_id]['status'] = 'cancelled'
                    _tracking_jobs[job_id]['message'] = f'Cancelled — {len(tracker.keyframes)} KF saved'
                    _tracking_jobs[job_id]['keyframes'] = tracker.keyframes
                    _tracking_jobs[job_id]['stats'] = _build_stats(tracker, frame_idx, model_name, time.time() - _tracking_start_time)
                    print(f"[AI-TRACKER] 🛑 Job {job_id} cancelled — {len(tracker.keyframes)} KF saved")
                    return
                
                current_time = start_time + (frame_idx / fps)
                if current_time > end_time + 0.05:
                    break
                
                # Process frame
                use_init = init_bbox_vid if frame_idx < 3 else None
                try:
                    result = tracker.process_frame(
                        frame, current_time, scale_x, scale_y, init_bbox_vid=use_init)
                except Exception as frame_err:
                    print(f"[AI-TRACKER] ⚠️ Frame {frame_idx} error: {frame_err}")
                    result = None
                
                # Update live box for frontend
                if result:
                    _live_boxes[job_id] = {
                        'box': result['box'],
                        'confidence': result['confidence'],
                        'source': result['source'],
                        'state': result['state'],
                        'timestamp': current_time,
                    }
                    
                    # Generate keyframe
                    if tracker.should_generate_keyframe(current_time):
                        tracker.add_keyframe(
                            current_time, result['box'],
                            result['confidence'], result['source'])
                
                # Auto-pause check — only if target genuinely lost for extended time
                if tracker.state == TrackerState.AUTO_PAUSED:
                    print(f"[AI-TRACKER] ⚠️ Job {job_id} auto-paused at {current_time:.1f}s "
                          f"(lost {tracker.frames_without_target} frames, "
                          f"locked_id={tracker.locked_track_id}, "
                          f"active_tracks={len(tracker.byte_tracker.tracks)})")
                    reader.release()
                    _tracking_jobs[job_id]['status'] = 'auto_paused'
                    _tracking_jobs[job_id]['progress'] = min(99, int((frame_idx / max(1, max_frames)) * 100))
                    _tracking_jobs[job_id]['message'] = f'⚠️ Target lost at {current_time:.1f}s — fix box & re-Track'
                    _tracking_jobs[job_id]['keyframes'] = tracker.keyframes
                    _tracking_jobs[job_id]['stats'] = _build_stats(tracker, frame_idx, model_name, time.time() - _tracking_start_time)
                    _tracking_jobs[job_id]['warnings'].append({
                        'time': current_time,
                        'message': f'Target lost ({tracker.frames_without_target} frames) — auto paused'
                    })
                    return
                
                # Update progress
                progress = min(99, int((frame_idx / max(1, max_frames)) * 100))
                _tracking_jobs[job_id]['progress'] = progress
                _tracking_jobs[job_id]['keyframes'] = tracker.keyframes
                state_tag = '🎯' if tracker.state == TrackerState.TRACKING else '⚠️'
                
                # Show correct device string during tracking
                active_dev = "CLOUD GPU" if (tracker.use_remote and tracker.remote_url) else _model_manager.device.upper()
                
                _tracking_jobs[job_id]['message'] = (
                    f'{state_tag} {model_name} | '
                    f'{current_time:.1f}s / {end_time:.1f}s | '
                    f'{len(tracker.keyframes)} KF | '
                    f'{active_dev}'
                )
                
                # Live stats for FPS badge during tracking
                elapsed = time.time() - _tracking_start_time
                _tracking_jobs[job_id]['stats'] = _build_stats(
                    tracker, frame_idx + 1, model_name, elapsed)
                
                frame_idx += 1
            
            # Done
            reader.release()
            _tracking_jobs[job_id]['status'] = 'done'
            _tracking_jobs[job_id]['progress'] = 100
            _tracking_jobs[job_id]['message'] = f'✅ Done — {len(tracker.keyframes)} keyframes'
            _tracking_jobs[job_id]['keyframes'] = tracker.keyframes
            _tracking_jobs[job_id]['stats'] = _build_stats(tracker, max_frames, model_name, time.time() - _tracking_start_time)
            print(f"[AI-TRACKER] ✅ Job {job_id} done — {len(tracker.keyframes)} KF, {tracker.ai_calls} AI calls")
        
        except Exception as e:
            import traceback
            traceback.print_exc()
            _tracking_jobs[job_id]['status'] = 'error'
            _tracking_jobs[job_id]['message'] = f'Error: {str(e)}'
            print(f"[AI-TRACKER] ❌ Job {job_id} error: {e}")
    
    thread = Thread(target=_run, daemon=True)
    thread.start()


def _build_stats(tracker, frame_count, model_name, elapsed_time=1.0):
    """Build stats dict for job result."""
    # Determine device based on whether we successfully used the remote connection
    device_name = _model_manager.device
    if tracker.use_remote and tracker.remote_url:
        device_name = "Cloud GPU"

    # Ensure time_taken is never zero (avoid div by zero in JS FPS calc)
    actual_time = max(0.1, elapsed_time)

    return {
        'total_frames': frame_count,
        'ai_calls': tracker.ai_calls,
        'ai_percentage': round((tracker.ai_calls / max(1, frame_count)) * 100, 1),
        'total_keyframes': len(tracker.keyframes),
        'model': model_name,
        'device': device_name,
        'engine': 'YOLO-Seg + ByteTrackLite',
        'time_taken': round(actual_time, 2),
    }
