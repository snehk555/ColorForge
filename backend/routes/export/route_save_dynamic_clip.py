"""Route: /api/save-dynamic-clip — Save keyframe clip data to JSON"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.export.save_clip_controller import (
    save_dynamic_clip_controller,
    clear_dynamic_clips_controller
)

bp = Blueprint('save_dynamic_clip', __name__)

@bp.route('/api/save-dynamic-clip', methods=['POST'])
def save_dynamic_clip():
    return save_dynamic_clip_controller(request.json)

@bp.route('/api/clear-dynamic-clips', methods=['POST'])
def clear_dynamic_clips():
    return clear_dynamic_clips_controller(request.json)
