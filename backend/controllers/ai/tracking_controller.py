import os
import uuid
from flask import jsonify

def track_subject_controller(data):
    """Controller logic for starting AI tracking"""
    try:
        video_path = data.get('video_path')
        start_time = float(data.get('start_time', 0))
        end_time = float(data.get('end_time', 0))
        init_bbox = data.get('init_bbox')
        player_size = data.get('player_size')
        config = data.get('config', {})
        model_name = data.get('model_name', 'nano-seg')
        track_duration = data.get('track_duration', None)

        if not video_path or not os.path.exists(video_path):
            return jsonify({"success": False, "error": "Video not found"})
        if not init_bbox:
            return jsonify({"success": False, "error": "init_bbox required"})
        if not player_size:
            return jsonify({"success": False, "error": "player_size required"})

        if track_duration and track_duration > 0:
            end_time = start_time + track_duration

        if end_time <= start_time:
            return jsonify({"success": False, "error": "end_time must be > start_time"})

        job_id = str(uuid.uuid4())[:8]

        print(f"\n  🎯 AI TRACKING START: Job {job_id} [{model_name}]")
        print(f"     Video: {os.path.basename(video_path)}")
        print(f"     Range: {start_time:.1f}s → {end_time:.1f}s ({end_time-start_time:.0f}s)")

        from services.ai.ai_tracker import track_subject_async

        track_subject_async(
            job_id=job_id, video_path=video_path,
            start_time=start_time, end_time=end_time,
            init_bbox=init_bbox, player_size=player_size,
            config=config, model_name=model_name,
        )

        return jsonify({
            "success": True, "job_id": job_id,
            "engine": f"YOLO-Seg ({model_name})",
            "message": f"Tracking started [{model_name}]"
        })

    except ImportError as e:
        return jsonify({"success": False, "error": f"Tracker module error: {e}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


def track_status_controller(data):
    """Controller logic for polling tracking job status"""
    try:
        job_id = data.get('job_id')
        if not job_id:
            return jsonify({"success": False, "error": "job_id required"})

        from services.ai.ai_tracker import get_tracking_status
        status = get_tracking_status(job_id)
        return jsonify({"success": True, **status})

    except ImportError:
        return jsonify({"success": False, "error": "Tracker not available"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


def track_cancel_controller(data):
    """Controller logic for canceling a tracking job"""
    try:
        job_id = data.get('job_id')
        if not job_id:
            return jsonify({"success": False, "error": "job_id required"})

        from services.ai.ai_tracker import cancel_tracking
        result = cancel_tracking(job_id)
        return jsonify({"success": True, **result})

    except ImportError:
        return jsonify({"success": False, "error": "Tracker not available"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})
