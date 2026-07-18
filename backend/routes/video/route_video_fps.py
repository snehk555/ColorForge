"""Route: /api/video-fps — Return video FPS via ffprobe"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.video.video_controller import video_fps_controller

bp = Blueprint('video_fps', __name__)

@bp.route('/api/video-fps', methods=['POST'])
def video_fps():
    return video_fps_controller(request.json)
