"""Route: /api/segment-cut-export — Export KEEP segments with per-frame crop + GPU NVENC"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.export.segment_controller import segment_cut_export_controller

bp = Blueprint('segment_cut_export', __name__)

@bp.route('/api/segment-cut-export', methods=['POST'])
def segment_cut_export():
    return segment_cut_export_controller(request.json)
