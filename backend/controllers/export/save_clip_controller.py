import os
import json
from flask import jsonify

DYNAMIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'outputs', 'dynamic')
os.makedirs(DYNAMIC_DIR, exist_ok=True)

def save_dynamic_clip_controller(data):
    try:
        video_path = data.get('video_path')
        base = os.path.splitext(os.path.basename(video_path))[0]
        json_path = os.path.join(DYNAMIC_DIR, f"{base}_dynamic.json")

        clips = []
        if os.path.exists(json_path):
            try:
                with open(json_path, 'r') as f:
                    content = f.read().strip()
                    if content:
                        clips = json.loads(content)
            except (json.JSONDecodeError, ValueError):
                clips = []

        clip_number = data.get('clip_number')
        clip_data = {
            'start_time': data.get('start_time'),
            'end_time': data.get('end_time'),
            'keyframes': data.get('keyframes', []),
            'source_keyframes': data.get('source_keyframes') or data.get('keyframes', []),
            'output_blocks': data.get('output_blocks', []),
            'player': data.get('player', {}),
            'aspect': data.get('aspect', 0.5625),
            'zoom': data.get('zoom', 1.0),
            'quality': data.get('quality', {}),
            'smooth_enabled': data.get('smooth_enabled', False),
            'smooth_strength': data.get('smooth_strength', 0.85),
            'jitter_enabled': data.get('jitter_enabled', False),
            'jitter_deadzone': data.get('jitter_deadzone', 3),
            'easing': data.get('easing', 'ease_out_cubic'),
            'grading': data.get('grading'),
        }

        if clip_number:
            for c in clips:
                if c.get('clip_number') == clip_number:
                    c.update(clip_data)
                    break
        else:
            clip_number = len(clips) + 1
            clip_data['clip_number'] = clip_number
            clips.append(clip_data)

        clips.sort(key=lambda clip: int(clip.get('clip_number', 0) or 0))

        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(clips, f, indent=2)

        return jsonify({"success": True, "clip_number": clip_number, "total_clips": len(clips)})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

def clear_dynamic_clips_controller(data):
    try:
        video_path = data.get('video_path')
        if not video_path:
            return jsonify({"success": False, "error": "No video path"})
        base = os.path.splitext(os.path.basename(video_path))[0]
        json_path = os.path.join(DYNAMIC_DIR, f"{base}_dynamic.json")
        deleted = False
        if os.path.exists(json_path):
            os.remove(json_path)
            deleted = True
        
        seg_path = os.path.join(DYNAMIC_DIR, f"{base}_segment.json")
        if os.path.exists(seg_path):
            os.remove(seg_path)
            deleted = True
        return jsonify({"success": True, "deleted": deleted, "message": "All saved clips cleared!"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


def _segment_json_path(video_path):
    base = os.path.splitext(os.path.basename(video_path))[0]
    return os.path.join(DYNAMIC_DIR, f"{base}_segment.json")


def _load_clips(json_path):
    if not os.path.exists(json_path):
        return []
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            content = f.read().strip()
            return json.loads(content) if content else []
    except (json.JSONDecodeError, ValueError):
        return []

def save_segment_clip_controller(data):
    try:
        video_path = data.get('video_path')
        if not video_path:
            return jsonify({"success": False, "error": "Video path missing"})

        json_path = _segment_json_path(video_path)
        clips = _load_clips(json_path)

        clip_number = data.get('clip_number')
        clip_data = {
            'start_time': data.get('start_time'),
            'end_time': data.get('end_time'),
            'keyframes': data.get('keyframes', []),
            'source_keyframes': data.get('source_keyframes') or data.get('keyframes', []),
            'output_blocks': data.get('output_blocks', []),
            'cut_removed_kfs': data.get('cut_removed_kfs', []),
            'audio_levels': data.get('audio_levels', []),
            'cut_removed_audio': data.get('cut_removed_audio', []),
            'player': data.get('player', {}),
            'aspect': data.get('aspect', 0.5625),
            'quality': data.get('quality', {}),
            'smooth_enabled': data.get('smooth_enabled', False),
            'smooth_strength': data.get('smooth_strength', 0.85),
            'jitter_enabled': data.get('jitter_enabled', False),
            'jitter_deadzone': data.get('jitter_deadzone', 3),
            'easing': data.get('easing', 'ease_out_cubic'),
            'grading': data.get('grading'),
        }

        if clip_number:
            found = False
            for c in clips:
                if c.get('clip_number') == clip_number:
                    c.update(clip_data)
                    found = True
                    break
            if not found:
                clip_data['clip_number'] = clip_number
                clips.append(clip_data)
        else:
            clip_number = len(clips) + 1
            clip_data['clip_number'] = clip_number
            clips.append(clip_data)

        clips.sort(key=lambda clip: int(clip.get('clip_number', 0) or 0))

        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(clips, f, indent=2)

        print(f"  ✂ Segment clip #{clip_number} saved ({len(clips)} total)")
        return jsonify({"success": True, "clip_number": clip_number, "total_clips": len(clips)})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

def load_segment_clips_controller(data):
    try:
        video_path = data.get('video_path')
        if not video_path:
            return jsonify({"success": False, "error": "Video path missing"})

        json_path = _segment_json_path(video_path)
        clips = _load_clips(json_path)
        clips.sort(key=lambda clip: int(clip.get('clip_number', 0) or 0))

        return jsonify({
            "success": True,
            "clips": clips,
            "total_clips": len(clips),
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})
