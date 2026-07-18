"""Route: /api/dynamic-export — V2 per-frame crop export with V5 easing + GPU NVENC"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

# We must import and re-export these for route_batch_dynamic.py and route_segment_export.py
from controllers.export.dynamic_controller import (
    dynamic_export_controller,
    EASINGS,
    QUALITY_PRESETS,
    RESOLUTION_MAP,
    build_video_encoder_args,
    build_grading_runtime,
    apply_grading_to_bgr,
    detect_local_gpu,
    _safe_print,
    DYNAMIC_DIR
)

bp = Blueprint('dynamic_export', __name__)

@bp.route('/api/dynamic-export', methods=['POST'])
def dynamic_export():
    return dynamic_export_controller(request.json)
