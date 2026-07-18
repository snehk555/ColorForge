"""Route: /api/detect-scenes — PySceneDetect with FFmpeg fallback"""
from flask import Blueprint, request
import sys
import os

# Add backend root to path to allow importing controllers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.ai.scene_controller import detect_scenes_controller

bp = Blueprint('detect_scenes', __name__)

@bp.route('/api/detect-scenes', methods=['POST'])
def detect_scenes():
    """
    Route handler for detecting scene cuts.
    The heavy lifting logic is delegated to the ai/scene_controller.
    """
    return detect_scenes_controller(request.json)
