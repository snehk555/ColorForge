"""Route: /api/analyze-audio-levels + /api/detect-silence — Audio analysis"""
from flask import Blueprint, request
import sys
import os

# Add backend root to path to allow importing controllers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.ai.audio_controller import analyze_audio_controller

bp = Blueprint('audio_analysis', __name__)

@bp.route('/api/analyze-audio-levels', methods=['POST'])
@bp.route('/api/detect-silence', methods=['POST'])
def analyze_audio_levels():
    """
    Route handler for audio level analysis.
    The heavy lifting logic is delegated to the ai/audio_controller.
    """
    return analyze_audio_controller(request.json)
