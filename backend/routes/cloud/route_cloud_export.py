"""
Route: /api/smart-export
Smart GPU Export Router — auto-detects best hardware and routes export.
Sends colab_exporter.py + export config to Colab, or falls back to local CPU export.
"""
from flask import Blueprint, request
import sys
import os

# Add backend root to path to allow importing controllers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.cloud.export_controller import (
    detect_hardware_controller,
    smart_export_controller,
    cloud_export_status_controller,
    cloud_export_cancel_controller,
    smart_batch_export_controller,
    smart_segment_export_controller
)

bp = Blueprint('cloud_export', __name__)

@bp.route('/api/detect-hardware', methods=['GET'])
def detect_hardware():
    return detect_hardware_controller(request.args.get('remote_url', '').strip().rstrip('/'))

@bp.route('/api/smart-export', methods=['POST'])
def smart_export():
    return smart_export_controller(request.json)

@bp.route('/api/cloud-export-status/<job_id>', methods=['GET'])
def cloud_export_status(job_id):
    return cloud_export_status_controller(job_id)

@bp.route('/api/cloud-export-cancel/<job_id>', methods=['POST'])
def cloud_export_cancel(job_id):
    return cloud_export_cancel_controller(job_id)

@bp.route('/api/smart-batch-export', methods=['POST'])
def smart_batch_export():
    return smart_batch_export_controller(request.json)

@bp.route('/api/smart-segment-export', methods=['POST'])
def smart_segment_export():
    return smart_segment_export_controller(request.json)
