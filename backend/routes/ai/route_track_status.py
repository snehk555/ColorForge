"""Route: /api/track-status — Poll tracking job status"""
from flask import Blueprint, request
import sys
import os

# Add backend root to path to allow importing controllers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.ai.tracking_controller import track_status_controller

bp = Blueprint('track_status', __name__)

@bp.route('/api/track-status', methods=['POST'])
def track_status():
    """
    Route handler for polling tracking status.
    The heavy lifting logic is delegated to the ai/tracking_controller.
    """
    return track_status_controller(request.json)
