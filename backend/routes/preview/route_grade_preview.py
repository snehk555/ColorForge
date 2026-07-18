"""Route: /api/grade-preview — Preview graded frame with mask (local or cloud)"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.preview.grade_preview_controller import grade_preview_controller

bp = Blueprint('grade_preview', __name__)

@bp.route('/api/grade-preview', methods=['POST'])
def grade_preview():
    return grade_preview_controller(request.json)
