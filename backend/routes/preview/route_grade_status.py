"""Route: /api/grade-status — Poll grading export progress"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.export.grade_controller import grade_status_controller

bp = Blueprint('grade_status', __name__)

@bp.route('/api/grade-status', methods=['GET'])
def grade_status():
    job_id = request.args.get('job_id')
    return grade_status_controller(job_id)
