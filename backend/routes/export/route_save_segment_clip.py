"""Route: /api/save-segment-clip — Save segment cut clip data to JSON"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.export.save_clip_controller import (
    save_segment_clip_controller,
    load_segment_clips_controller
)

bp = Blueprint('save_segment_clip', __name__)

@bp.route('/api/save-segment-clip', methods=['POST'])
def save_segment_clip():
    return save_segment_clip_controller(request.json)

@bp.route('/api/load-segment-clips', methods=['POST'])
def load_segment_clips():
    return load_segment_clips_controller(request.json)
