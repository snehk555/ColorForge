"""
Route: /api/cloud-track-drive
Sends Google Drive path to Colab for processing directly from Drive.
"""
import sys
import os
from flask import Blueprint, request

# Add backend root to path to allow importing controllers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.cloud.drive_controller import (
    cloud_track_drive_controller,
    cloud_drive_status_controller,
    cloud_drive_cancel_controller,
    cloud_drive_list_controller
)

bp = Blueprint('cloud_drive', __name__)

@bp.route('/api/cloud-track-drive', methods=['POST'])
def cloud_track_drive():
    return cloud_track_drive_controller(request.json)

@bp.route('/api/cloud-drive-status/<job_id>', methods=['GET'])
def cloud_drive_status(job_id):
    return cloud_drive_status_controller(job_id)

@bp.route('/api/cloud-drive-cancel/<job_id>', methods=['POST'])
def cloud_drive_cancel(job_id):
    return cloud_drive_cancel_controller(job_id)

@bp.route('/api/cloud-drive-list', methods=['POST'])
def cloud_drive_list():
    return cloud_drive_list_controller(request.json)
