# ColorForge Routes — DynamicMode + Color Grading Blueprints

# ── Video routes ──
from .video.route_video_fps import bp as video_fps_bp
from .video.route_stream_video import bp as stream_video_bp
from .video.route_pick_file import bp as pick_file_bp
from .video.route_video_info import bp as video_info_bp

# ── AI routes ──
from .ai.route_detect_scenes import bp as detect_scenes_bp
from .ai.route_audio_analysis import bp as audio_analysis_bp
from .ai.route_track_subject import bp as track_subject_bp
from .ai.route_track_status import bp as track_status_bp
from .ai.route_track_cancel import bp as track_cancel_bp
from .ai.route_mask_frame import bp as mask_frame_bp
from .ai.route_sam3_prompt import bp as sam3_prompt_bp

# ── Export routes ──
from .export.route_save_dynamic_clip import bp as save_dynamic_clip_bp
from .export.route_save_segment_clip import bp as save_segment_clip_bp
from .export.route_dynamic_export import bp as dynamic_export_bp
from .export.route_segment_export import bp as segment_export_bp
from .export.route_batch_dynamic import bp as batch_dynamic_bp
from .export.route_batch_segment import bp as batch_segment_bp
from .export.route_grade_export import bp as grade_export_bp

# ── Cloud routes ──
from .cloud.route_cloud_upload import bp as cloud_upload_bp
from .cloud.route_cloud_drive import bp as cloud_drive_bp
from .cloud.route_cloud_export import bp as cloud_export_bp

# ── Preview routes ──
from .preview.route_grade_preview import bp as grade_preview_bp
from .preview.route_grade_status import bp as grade_status_bp

ALL_BLUEPRINTS = [
    # Video
    video_fps_bp,
    stream_video_bp,
    pick_file_bp,
    video_info_bp,
    # AI
    detect_scenes_bp,
    audio_analysis_bp,
    track_subject_bp,
    track_status_bp,
    track_cancel_bp,
    mask_frame_bp,
    sam3_prompt_bp,
    # Export
    save_dynamic_clip_bp,
    save_segment_clip_bp,
    dynamic_export_bp,
    segment_export_bp,
    batch_dynamic_bp,
    batch_segment_bp,
    grade_export_bp,
    # Cloud
    cloud_upload_bp,
    cloud_drive_bp,
    cloud_export_bp,
    # Preview
    grade_preview_bp,
    grade_status_bp,
]
