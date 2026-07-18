"""
═══════════════════════════════════════════════════════════
pyav_reader.py — Frame-Accurate Video Reader (PyAV / OpenCV fallback)
═══════════════════════════════════════════════════════════
Replaces cv2.VideoCapture seeking with PyAV's precise decode timeline.
Falls back to OpenCV if PyAV is not installed.
"""
import os

# ── Try importing PyAV; remember availability ──
_HAS_PYAV = False
try:
    import av as _av
    _HAS_PYAV = True
except ImportError:
    _av = None


def has_pyav():
    """Return True if the av (PyAV) library is available."""
    return _HAS_PYAV


def _safe_print(*parts):
    text = ' '.join(str(p) for p in parts)
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode('ascii', errors='replace').decode('ascii'))


# ═══════════════════════════════════════════════════════════
#  PyAV-based reader — frame-accurate sequential decode
# ═══════════════════════════════════════════════════════════
class PyAVReader:
    """
    Frame-accurate video reader that wraps PyAV (FFmpeg bindings).
    It decodes sequentially from the nearest keyframe to the target
    time, guaranteeing millisecond-level sync with audio extracted
    by FFmpeg.
    """

    def __init__(self, video_path, gpu_available=False):
        if not _HAS_PYAV:
            raise RuntimeError("PyAV is not installed")
        self._path = video_path
        self._gpu = gpu_available
        # Open with thread-level parallelism (safe for CPU & GPU)
        decode_opts = {"threads": "auto"}
        self._container = _av.open(video_path, options=decode_opts)
        self._stream = self._container.streams.video[0]
        # Enable multi-threaded frame-level decoding for speed
        self._stream.thread_type = "AUTO"
        self._fps = float(self._stream.average_rate or self._stream.rate or 30)
        self._time_base = float(self._stream.time_base)
        self._last_seek_time = -1.0

    @property
    def fps(self):
        return self._fps

    def seek_to(self, target_seconds):
        """
        Seek to the nearest keyframe BEFORE target_seconds.
        The next call to read_frames_in_range() will decode
        forward to the exact target.
        """
        target_pts = int(target_seconds / self._time_base)
        # Seek backward to the nearest I-frame
        self._container.seek(target_pts, stream=self._stream, backward=True)
        self._last_seek_time = target_seconds

    def read_frames_in_range(self, start_sec, num_frames):
        """
        Generator: yields exactly `num_frames` BGR numpy arrays
        starting from `start_sec`.  Frames before `start_sec` are
        decoded but silently skipped (achieving frame-accuracy).
        """
        import cv2
        self.seek_to(start_sec)
        yielded = 0
        last_frame = None
        for frame in self._container.decode(self._stream):
            frame_time = float(frame.pts * self._time_base) if frame.pts is not None else -1.0
            # Skip frames that are before our target start time
            # Use a small tolerance (half a frame duration) to avoid off-by-one
            half_frame = 0.5 / self._fps
            if frame_time < (start_sec - half_frame):
                continue
            # Convert PyAV frame → OpenCV BGR numpy array
            img = frame.to_ndarray(format='bgr24')
            last_frame = img
            yield img
            yielded += 1
            if yielded >= num_frames:
                break

        # If the requested frames exceed the actual video duration,
        # we pad / freeze-frame using the final decoded frame.
        if yielded < num_frames and last_frame is not None:
            while yielded < num_frames:
                yield last_frame
                yielded += 1

    def release(self):
        """Close the container gracefully."""
        try:
            self._container.close()
        except Exception:
            pass

    def __del__(self):
        self.release()


# ═══════════════════════════════════════════════════════════
#  OpenCV fallback reader — original behaviour (approximate seek)
# ═══════════════════════════════════════════════════════════
class OpenCVReader:
    """
    Fallback video reader using cv2.VideoCapture.
    Kept for backward compatibility when PyAV is not installed.
    """

    def __init__(self, video_path, gpu_available=False):
        import cv2
        self._cap = cv2.VideoCapture(video_path)
        if not self._cap.isOpened():
            raise RuntimeError(f"Cannot open video: {video_path}")
        self._fps = self._cap.get(cv2.CAP_PROP_FPS) or 30.0

    @property
    def fps(self):
        return self._fps

    def seek_to(self, target_seconds):
        self._cap.set(cv2.CAP_PROP_POS_MSEC, target_seconds * 1000)

    def read_frames_in_range(self, start_sec, num_frames):
        import cv2
        self._cap.set(0, start_sec * 1000)  # CAP_PROP_POS_MSEC
        yielded = 0
        last_frame = None
        for _ in range(num_frames):
            ret, frame = self._cap.read()
            if not ret or frame is None:
                break
            last_frame = frame
            yield frame
            yielded += 1

        if yielded < num_frames and last_frame is not None:
            while yielded < num_frames:
                yield last_frame
                yielded += 1

    def release(self):
        try:
            self._cap.release()
        except Exception:
            pass

    def __del__(self):
        self.release()


# ═══════════════════════════════════════════════════════════
#  Factory function — auto-selects best available reader
# ═══════════════════════════════════════════════════════════
def open_video(video_path, gpu_available=False):
    """
    Open a video file with the best available reader.
    Returns a PyAVReader if the `av` library is installed,
    otherwise falls back to OpenCVReader.

    Both readers expose the same interface:
      .fps            → float
      .seek_to(sec)   → seek to time
      .read_frames_in_range(start_sec, num_frames)  → generator of BGR frames
      .release()      → close
    """
    if _HAS_PYAV:
        try:
            reader = PyAVReader(video_path, gpu_available=gpu_available)
            _safe_print(f"  [VIDEO] Opened with PyAV (frame-accurate sync)")
            return reader
        except Exception as e:
            _safe_print(f"  [VIDEO] PyAV open failed ({e}), falling back to OpenCV")

    reader = OpenCVReader(video_path, gpu_available=gpu_available)
    _safe_print(f"  [VIDEO] Opened with OpenCV (approximate seek)")
    return reader
