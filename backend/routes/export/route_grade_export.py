"""Route: /api/grade-export — Export graded video (local or cloud)"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.export.grade_controller import (
    grade_export_controller,
    grade_status_controller
)

bp = Blueprint('grade_export', __name__)

@bp.route('/api/grade-export', methods=['POST'])
def grade_export():
    return grade_export_controller(request.json)

@bp.route('/api/grade-status', methods=['GET'])
def grade_status():
    job_id = request.args.get('job_id')
    return grade_status_controller(job_id)
