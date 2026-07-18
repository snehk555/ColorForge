"""Route: /api/batch-segment-export — Batch export all segment clips"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.export.batch_controller import batch_segment_export_controller

bp = Blueprint('batch_segment', __name__)

@bp.route('/api/batch-segment-export', methods=['POST'])
def batch_segment_export():
    return batch_segment_export_controller(request.json)
