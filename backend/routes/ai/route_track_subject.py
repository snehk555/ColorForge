"""Route: /api/track-subject — Start AI tracking"""
from flask import Blueprint, request
import sys
import os

# Add backend root to path to allow importing controllers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.ai.tracking_controller import track_subject_controller

bp = Blueprint('track_subject', __name__)

@bp.route('/api/track-subject', methods=['POST'])
def track_subject():
    """
    Route handler for starting AI tracking.
    The heavy lifting logic is delegated to the ai/tracking_controller.
    """
    return track_subject_controller(request.json)
