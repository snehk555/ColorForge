"""Route: /api/batch-dynamic-export — Batch export all dynamic clips"""
from flask import Blueprint, request
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.export.batch_controller import batch_dynamic_export_controller

bp = Blueprint('batch_dynamic', __name__)

@bp.route('/api/batch-dynamic-export', methods=['POST'])
def batch_dynamic_export():
    return batch_dynamic_export_controller(request.json)
