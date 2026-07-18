"""Route: /api/pick-file — Native Windows file dialog"""
from flask import Blueprint
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.video.video_controller import pick_file_controller

bp = Blueprint('pick_file', __name__)

@bp.route('/api/pick-file')
def pick_file():
    return pick_file_controller()
