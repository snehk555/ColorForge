"""Route: /api/stream-video — Stream local video with Range support"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.video.video_controller import stream_video_controller

bp = Blueprint('stream_video', __name__)

@bp.route('/api/stream-video')
def stream_video():
    path = request.args.get('path', '')
    range_header = request.headers.get('Range')
    return stream_video_controller(path, range_header)
