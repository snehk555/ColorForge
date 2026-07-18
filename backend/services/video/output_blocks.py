"""Shared ordered output-block helpers for local and cloud export."""
from __future__ import annotations

import time
import random

DEFAULT_LAST_DURATION = 0.5
TIME_EPSILON = 0.001


def round_time(value):
    return round(float(value or 0) * 1000) / 1000


def _normalize_box(box):
    box = box or {}
    return {
        'x': round(float(box.get('x', 0) or 0)),
        'y': round(float(box.get('y', 0) or 0)),
        'w': round(float(box.get('w', 0) or 0)),
        'h': round(float(box.get('h', 0) or 0)),
    }


def _keyframe_signature(keyframe):
    box = _normalize_box(keyframe.get('box'))
    return (
        round_time(keyframe.get('time', 0)),
        box['x'],
        box['y'],
        box['w'],
        box['h'],
        keyframe.get('source', 'manual'),
        keyframe.get('type', 'hold'),
    )


def _get_max_label(keyframes):
    max_label = 0
    for keyframe in keyframes or []:
      # defensive around malformed files
        try:
            max_label = max(max_label, int(keyframe.get('label_number', 0) or 0))
        except Exception:
            pass
    return max_label


def normalize_source_keyframes(keyframes, previous_keyframes=None):
    previous_keyframes = previous_keyframes or []
    prev_by_id = {}
    prev_by_signature = {}
    for keyframe in previous_keyframes:
        if keyframe.get('source_id'):
            prev_by_id[keyframe['source_id']] = keyframe
        prev_by_signature[_keyframe_signature(keyframe)] = keyframe

    sortable = [
        keyframe for keyframe in (keyframes or [])
        if keyframe is not None and keyframe.get('time') is not None
    ]
    sortable.sort(key=lambda item: float(item.get('time', 0) or 0))
    next_label = max(_get_max_label(sortable), _get_max_label(previous_keyframes)) + 1

    normalized = []
    for index, keyframe in enumerate(sortable):
        signature = _keyframe_signature(keyframe)
        prev_match = prev_by_id.get(keyframe.get('source_id')) or prev_by_signature.get(signature)
        label_number = keyframe.get('label_number')
        try:
            label_number = int(label_number)
        except Exception:
            label_number = None
        if label_number is None:
            try:
                label_number = int((prev_match or {}).get('label_number'))
            except Exception:
                label_number = None
        if label_number is None:
            label_number = next_label
            next_label += 1
        normalized.append({
            **keyframe,
            'time': round_time(keyframe.get('time', 0)),
            'box': _normalize_box(keyframe.get('box')),
            'source_id': keyframe.get('source_id')
            or (prev_match or {}).get('source_id')
            or f"src_{int(time.time() * 1000)}_{index}_{random.randint(1000, 9999)}",
            'label_number': label_number,
        })
    return normalized


def _build_default_duration_map(source_keyframes, clip_start=None, clip_end=None):
    defaults = {}
    for index, keyframe in enumerate(source_keyframes):
        source_start = round_time(keyframe.get('time', 0))
        next_keyframe = source_keyframes[index + 1] if index + 1 < len(source_keyframes) else None
        if next_keyframe:
            duration = round_time(next_keyframe.get('time', 0) - source_start)
        else:
            duration = DEFAULT_LAST_DURATION
        if next_keyframe is None and clip_end is not None and float(clip_end) > source_start:
            duration = round_time(float(clip_end) - source_start)
        if index == 0 and clip_start is not None and float(clip_start) > source_start:
            duration = max(TIME_EPSILON, round_time(duration - (float(clip_start) - source_start)))
        defaults[keyframe['source_id']] = max(TIME_EPSILON, duration or DEFAULT_LAST_DURATION)
    return defaults


def _attach_timeline_metadata(blocks):
    lane_cursor = 0.0
    export_cursor = 0.0
    enriched = []
    for block in blocks:
        duration = round_time(block.get('duration', 0))
        lane_start = None if block.get('deleted') else round_time(lane_cursor)
        lane_end = None if block.get('deleted') else round_time(lane_cursor + duration)
        if not block.get('deleted'):
            lane_cursor = lane_end

        export_visible = (not block.get('deleted')) and (not block.get('removed'))
        export_start = round_time(export_cursor) if export_visible else None
        export_end = round_time(export_cursor + duration) if export_visible else None
        if export_visible:
            export_cursor = export_end

        enriched.append({
            **block,
            'timeline_start': lane_start,
            'timeline_end': lane_end,
            'export_timeline_start': export_start,
            'export_timeline_end': export_end,
        })
    return enriched


def build_output_blocks(source_keyframes, output_blocks=None, clip_start=None, clip_end=None):
    source_keyframes = normalize_source_keyframes(source_keyframes)
    source_by_id = {keyframe['source_id']: keyframe for keyframe in source_keyframes}
    source_order = {keyframe['source_id']: index for index, keyframe in enumerate(source_keyframes)}
    default_durations = _build_default_duration_map(source_keyframes, clip_start=clip_start, clip_end=clip_end)

    blocks = []
    seen_originals = set()
    for block in output_blocks or []:
        source_id = block.get('source_keyframe_id')
        if not source_id or source_id not in source_by_id:
            continue
        copy_index = int(block.get('copy_index', 0) or 0)
        fresh_default = default_durations.get(source_id, DEFAULT_LAST_DURATION)
        # Preserve user-explicitly-set duration; otherwise always use fresh default
        if block.get('_userOverrideDuration'):
            use_duration = block.get('duration', fresh_default)
        else:
            use_duration = fresh_default
        blocks.append({
            **block,
            'instance_id': block.get('instance_id') or f"blk_{int(time.time() * 1000)}_{random.randint(1000, 9999)}",
            'source_keyframe_id': source_id,
            'copy_index': copy_index,
            'duration': max(TIME_EPSILON, round_time(use_duration)),
            'audio_enabled': block.get('audio_enabled', True) is not False,
            'deleted': bool(block.get('deleted', False)),
            'removed': bool(block.get('removed', False)),
        })
        if copy_index == 0:
            seen_originals.add(source_id)

    for keyframe in source_keyframes:
        if keyframe['source_id'] in seen_originals:
            continue
        blocks.append({
            'instance_id': f"blk_{int(time.time() * 1000)}_{random.randint(1000, 9999)}",
            'source_keyframe_id': keyframe['source_id'],
            'copy_index': 0,
            'duration': default_durations[keyframe['source_id']],
            'audio_enabled': True,
            'deleted': False,
            'removed': False,
        })

    original_order = [
        block['source_keyframe_id']
        for block in blocks
        if int(block.get('copy_index', 0) or 0) == 0
    ]
    current_original_order = {source_id: index for index, source_id in enumerate(original_order)}
    copy_counts = {}
    seen_originals = set()
    refreshed = []
    for block in blocks:
        source_keyframe = source_by_id[block['source_keyframe_id']]
        copy_index = int(block.get('copy_index', 0) or 0)
        if copy_index == 0 and block['source_keyframe_id'] in seen_originals:
            copy_index = copy_counts.get(block['source_keyframe_id'], 0) + 1
            copy_counts[block['source_keyframe_id']] = copy_index
        elif copy_index > 0:
            copy_counts[block['source_keyframe_id']] = copy_counts.get(block['source_keyframe_id'], 0) + 1
            copy_index = max(copy_index, copy_counts[block['source_keyframe_id']])
        else:
            seen_originals.add(block['source_keyframe_id'])
            copy_counts.setdefault(block['source_keyframe_id'], 0)
        original_idx = source_order.get(block['source_keyframe_id'], 0)
        current_idx = current_original_order.get(block['source_keyframe_id'], original_idx)
        status = 'copied' if copy_index > 0 else ('moved' if current_idx != original_idx else 'original')
        fresh_default = default_durations.get(block['source_keyframe_id'], DEFAULT_LAST_DURATION)
        if block.get('_userOverrideDuration'):
            use_duration = block.get('duration', fresh_default)
        else:
            use_duration = fresh_default
        duration = max(TIME_EPSILON, round_time(use_duration))
        source_start = round_time(source_keyframe['time'])
        if clip_start is not None and source_start < float(clip_start):
            source_start = round_time(float(clip_start))
        source_end = round_time(source_start + duration)
        if clip_end is not None and source_end > float(clip_end):
            source_end = round_time(float(clip_end))
            duration = max(TIME_EPSILON, round_time(source_end - source_start))
        label_base = f"#{source_keyframe['label_number']}"
        refreshed.append({
            **block,
            'copy_index': copy_index,
            'label_base': label_base,
            'display_label': f"{label_base} copy-{copy_index}" if copy_index > 0 else label_base,
            'source_start': source_start,
            'source_end': source_end,
            'duration': duration,
            'audio_enabled': block.get('audio_enabled', True) is not False,
            'deleted': bool(block.get('deleted', False)),
            'removed': bool(block.get('removed', False)),
            'status': status,
        })
    return _attach_timeline_metadata(refreshed)


def derive_legacy_output_blocks(source_keyframes, removed_kfs=None, clip_start=None, clip_end=None):
    blocks = build_output_blocks(source_keyframes, [], clip_start=clip_start, clip_end=clip_end)
    removed_set = set(removed_kfs or [])
    for index, block in enumerate(blocks):
        if f'kf_{index}' in removed_set:
            block['removed'] = True
    return blocks


def active_output_blocks(source_keyframes, output_blocks=None, clip_start=None, clip_end=None):
    blocks = build_output_blocks(source_keyframes, output_blocks, clip_start=clip_start, clip_end=clip_end)
    return [
        block for block in blocks
        if not block.get('deleted')
        and not block.get('removed')
        and float(block.get('duration', 0) or 0) > TIME_EPSILON
    ]
