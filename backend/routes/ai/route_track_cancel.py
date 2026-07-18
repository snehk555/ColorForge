"""Route: /api/track-cancel — Cancel a running tracking job"""
from flask import Blueprint, request
import sys
import os

# Add backend root to path to allow importing controllers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.ai.tracking_controller import track_cancel_controller

bp = Blueprint('track_cancel', __name__)

@bp.route('/api/track-cancel', methods=['POST'])
def track_cancel():
    """
    Route handler for canceling tracking jobs.
    The heavy lifting logic is delegated to the ai/tracking_controller.
    """
    return track_cancel_controller(request.json)
