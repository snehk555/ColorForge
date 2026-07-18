"""
Route: /api/cloud-track-upload
Cuts the video segment locally with ffmpeg, uploads to Colab, polls for results.
"""
from flask import Blueprint, request
import sys
import os

# Add backend root to path to allow importing controllers
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from controllers.cloud.upload_controller import (
    cloud_track_upload_controller,
    cloud_job_status_controller,
    cloud_job_cancel_controller
)

bp = Blueprint('cloud_upload', __name__)

@bp.route('/api/cloud-track-upload', methods=['POST'])
def cloud_track_upload():
    return cloud_track_upload_controller(request.json)

@bp.route('/api/cloud-job-status/<job_id>', methods=['GET'])
def cloud_job_status(job_id):
    return cloud_job_status_controller(job_id)

@bp.route('/api/cloud-job-cancel/<job_id>', methods=['POST'])
def cloud_job_cancel(job_id):
    return cloud_job_cancel_controller(job_id)
