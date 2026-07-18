"""Route: /api/video-info — Video dimensions, duration, FPS via ffprobe"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.video.video_controller import video_info_controller

bp = Blueprint('video_info', __name__)

@bp.route('/api/video-info')
def video_info():
    path = request.args.get('path', '')
    return video_info_controller(path)
