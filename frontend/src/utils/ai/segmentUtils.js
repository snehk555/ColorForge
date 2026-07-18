const SEGMENT_EPS = 0.05

const roundTime = (value) => Math.round(value * 1000) / 1000

const sortKeyframes = (keyframes = []) => [...keyframes].sort((a, b) => a.time - b.time)

export const getKeyframeStableId = (keyframe) => `kf_t_${roundTime(Number(keyframe?.time || 0)).toFixed(3)}`

export const getAudioStableId = (level) => {
  const start = roundTime(Number(level?.time || 0)).toFixed(3)
  const end = roundTime(Number(level?.end_time || 0)).toFixed(3)
  return `audio_t_${start}_${end}`
}

export function buildKeyframeIntervals(keyframes = []) {
  const sorted = sortKeyframes(keyframes)
  return sorted.map((keyframe, index) => {
    const nextTime = index + 1 < sorted.length ? sorted[index + 1].time : keyframe.time + 0.5
    return {
      id: getKeyframeStableId(keyframe),
      backendId: `kf_${index}`,
      index,
      start: roundTime(keyframe.time),
      end: roundTime(Math.max(keyframe.time + SEGMENT_EPS, nextTime)),
      source: keyframe.source || 'manual',
      keyframe,
    }
  })
}

export function buildAudioIntervals(levels = []) {
  return levels.map((level, index) => ({
    id: getAudioStableId(level),
    backendId: `audio_${index}`,
    index,
    start: roundTime(level.time),
    end: roundTime(level.end_time),
    category: level.category || 'normal',
    levelDb: Number(level.level_db ?? -100),
    level,
  }))
}

function mergeAdjacentSegments(segments = []) {
  const merged = []
  for (const segment of segments) {
    if (segment.end <= segment.start + SEGMENT_EPS) continue
    const last = merged[merged.length - 1]
    if (last && Math.abs(last.end - segment.start) <= SEGMENT_EPS) {
      last.end = segment.end
      continue
    }
    merged.push({ ...segment })
  }
  return merged
}

export function buildKeyframeKeepSegments(keyframes = [], removedIds = []) {
  const removed = new Set(removedIds)
  const active = buildKeyframeIntervals(keyframes)
    .filter((segment) => !removed.has(segment.id))
    .map((segment) => ({
      start: segment.start,
      end: segment.end,
      state: 'keep',
      source: 'keyframes',
    }))
  return mergeAdjacentSegments(active)
}

export function buildAudioKeepSegments(levels = [], removedIds = []) {
  const removed = new Set(removedIds)
  const active = buildAudioIntervals(levels)
    .filter((segment) => !removed.has(segment.id))
    .map((segment) => ({
      start: segment.start,
      end: segment.end,
      state: 'keep',
      source: 'audio',
    }))
  return mergeAdjacentSegments(active)
}

export function intersectSegments(primary = [], secondary = []) {
  const result = []
  for (const left of primary) {
    for (const right of secondary) {
      const start = Math.max(left.start, right.start)
      const end = Math.min(left.end, right.end)
      if (end > start + SEGMENT_EPS) {
        result.push({ start: roundTime(start), end: roundTime(end), state: 'keep', source: 'hybrid' })
      }
    }
  }
  return mergeAdjacentSegments(result)
}

export function buildDerivedKeepSegments(keyframes = [], removedKeyframeIds = [], levels = [], removedAudioIds = []) {
  const kfKeep = buildKeyframeKeepSegments(keyframes, removedKeyframeIds)
  if (kfKeep.length === 0) return []
  if (!levels.length) return kfKeep
  const audioKeep = buildAudioKeepSegments(levels, removedAudioIds)
  if (audioKeep.length === 0) return []
  return intersectSegments(kfKeep, audioKeep)
}

export function toBackendRemovedKeyframeIds(keyframes = [], removedStableIds = []) {
  const removed = new Set(removedStableIds)
  return buildKeyframeIntervals(keyframes)
    .filter((segment) => removed.has(segment.id))
    .map((segment) => segment.backendId)
}

export function toBackendRemovedAudioIds(levels = [], removedStableIds = []) {
  const removed = new Set(removedStableIds)
  return buildAudioIntervals(levels)
    .filter((segment) => removed.has(segment.id))
    .map((segment) => segment.backendId)
}

export function fromBackendRemovedKeyframeIds(keyframes = [], backendIds = []) {
  const backend = new Set(backendIds)
  return buildKeyframeIntervals(keyframes)
    .filter((segment) => backend.has(segment.backendId))
    .map((segment) => segment.id)
}

export function fromBackendRemovedAudioIds(levels = [], backendIds = []) {
  const backend = new Set(backendIds)
  return buildAudioIntervals(levels)
    .filter((segment) => backend.has(segment.backendId))
    .map((segment) => segment.id)
}
