"""Route: /api/sam3-prompt — Interactive SAM3 segmentation with dots/boxes"""
from flask import Blueprint, request
import sys
import os

# Add backend root to path to allow importing controllers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.ai.sam3_controller import sam3_prompt_controller

bp = Blueprint('sam3_prompt', __name__)

@bp.route('/api/sam3-prompt', methods=['POST'])
def sam3_prompt():
    """
    Route handler for interactive SAM3 segmentation.
    The heavy lifting logic is delegated to the ai/sam3_controller.
    """
    return sam3_prompt_controller(request.json)
