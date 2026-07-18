"""Route: /api/mask-frame — Generate mask for a video frame"""
from flask import Blueprint, request
import sys
import os

# Add backend root to path to allow importing controllers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.ai.sam3_controller import mask_frame_controller

bp = Blueprint('mask_frame', __name__)

@bp.route('/api/mask-frame', methods=['POST'])
def mask_frame():
    """
    Route handler for generating segmentation mask for a specific video frame.
    The heavy lifting logic is delegated to the ai/sam3_controller.
    """
    return mask_frame_controller(request.json)
