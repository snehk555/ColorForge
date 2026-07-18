const DEFAULT_LAST_DURATION = 0.5
const TIME_EPSILON = 0.001

const roundTime = (value) => Math.round((Number(value) || 0) * 1000) / 1000
const uniqueIds = (values = []) => [...new Set((Array.isArray(values) ? values : []).filter(Boolean))]

const roundBox = (box = {}) => ({
  x: Math.round(Number(box.x) || 0),
  y: Math.round(Number(box.y) || 0),
  w: Math.round(Number(box.w) || 0),
  h: Math.round(Number(box.h) || 0),
})

const buildKeyframeSignature = (keyframe = {}) => {
  const box = roundBox(keyframe.box)
  return [
    roundTime(keyframe.time),
    box.x,
    box.y,
    box.w,
    box.h,
    keyframe.source || 'manual',
    keyframe.type || 'hold',
  ].join('|')
}

const getMaxLabelNumber = (keyframes = []) => keyframes.reduce((maxValue, keyframe) => {
  const labelNumber = Number(keyframe?.label_number)
  return Number.isFinite(labelNumber) ? Math.max(maxValue, labelNumber) : maxValue
}, 0)

export function normalizeSourceKeyframes(keyframes = [], previousKeyframes = []) {
  const prevById = new Map()
  const prevBySignature = new Map()

  previousKeyframes.forEach((keyframe) => {
    if (keyframe?.source_id) {
      prevById.set(keyframe.source_id, keyframe)
    }
    prevBySignature.set(buildKeyframeSignature(keyframe), keyframe)
  })

  const sorted = [...(Array.isArray(keyframes) ? keyframes : [])]
    .filter((keyframe) => keyframe && Number.isFinite(Number(keyframe.time)))
    .sort((left, right) => Number(left.time) - Number(right.time))

  let nextLabel = Math.max(getMaxLabelNumber(sorted), getMaxLabelNumber(previousKeyframes)) + 1

  return sorted.map((keyframe, index) => {
    const signature = buildKeyframeSignature(keyframe)
    const prevMatch = (keyframe.source_id && prevById.get(keyframe.source_id)) || prevBySignature.get(signature)
    const normalized = {
      ...keyframe,
      time: roundTime(keyframe.time),
      box: roundBox(keyframe.box),
      source_id: keyframe.source_id || prevMatch?.source_id || `src_${Date.now()}_${index}_${Math.random().toString(36).slice(2, 8)}`,
      label_number: Number.isFinite(Number(keyframe.label_number))
        ? Number(keyframe.label_number)
        : (Number.isFinite(Number(prevMatch?.label_number)) ? Number(prevMatch.label_number) : nextLabel++),
    }
    return normalized
  })
}

const isValidTimeLimit = (val) => val !== null && val !== '' && Number.isFinite(Number(val))

const buildDefaultDurationMap = (sourceKeyframes = [], clipStart = null, clipEnd = null) => {
  const defaults = new Map()
  sourceKeyframes.forEach((keyframe, index) => {
    const sourceStart = roundTime(keyframe.time)
    const nextKeyframe = sourceKeyframes[index + 1]
    let duration = nextKeyframe
      ? roundTime(nextKeyframe.time - sourceStart)
      : DEFAULT_LAST_DURATION

    if (!nextKeyframe && isValidTimeLimit(clipEnd) && Number(clipEnd) > sourceStart) {
      duration = roundTime(Number(clipEnd) - sourceStart)
    }
    if (index === 0 && isValidTimeLimit(clipStart) && Number(clipStart) > sourceStart) {
      duration = Math.max(TIME_EPSILON, roundTime(duration - (Number(clipStart) - sourceStart)))
    }
    defaults.set(keyframe.source_id, Math.max(TIME_EPSILON, duration || DEFAULT_LAST_DURATION))
  })
  return defaults
}

const withTimelineMetadata = (blocks = []) => {
  let laneCursor = 0
  let exportCursor = 0

  return blocks.map((block) => {
    const laneStart = block.deleted ? null : roundTime(laneCursor)
    const laneEnd = block.deleted ? null : roundTime(laneCursor + block.duration)
    if (!block.deleted) {
      laneCursor = laneEnd
    }

    const exportVisible = !block.deleted && !block.removed
    const exportStart = exportVisible ? roundTime(exportCursor) : null
    const exportEnd = exportVisible ? roundTime(exportCursor + block.duration) : null
    if (exportVisible) {
      exportCursor = exportEnd
    }

    return {
      ...block,
      timeline_start: laneStart,
      timeline_end: laneEnd,
      export_timeline_start: exportStart,
      export_timeline_end: exportEnd,
    }
  })
}

function refreshOutputBlocks(blocks = [], sourceKeyframes = [], { clipStart = null, clipEnd = null } = {}) {
  const sourceById = new Map(sourceKeyframes.map((keyframe) => [keyframe.source_id, keyframe]))
  const sourceOrder = new Map(sourceKeyframes.map((keyframe, index) => [keyframe.source_id, index]))
  const defaultDurations = buildDefaultDurationMap(sourceKeyframes, clipStart, clipEnd)
  const originalOrder = blocks
    .filter((block) => Number(block.copy_index || 0) === 0)
    .map((block) => block.source_keyframe_id)
  const originalOrderMap = new Map(originalOrder.map((sourceId, index) => [sourceId, index]))
  const copyCounts = new Map()
  const seenOriginals = new Set()

  const refreshed = blocks
    .filter((block) => sourceById.has(block.source_keyframe_id))
    .map((block, blockIndex) => {
      const sourceKeyframe = sourceById.get(block.source_keyframe_id)
      let resolvedCopyIndex = Number(block.copy_index || 0)
      const copyCount = copyCounts.get(block.source_keyframe_id) || 0
      if (resolvedCopyIndex === 0 && seenOriginals.has(block.source_keyframe_id)) {
        resolvedCopyIndex = copyCount + 1
      } else if (resolvedCopyIndex > 0) {
        resolvedCopyIndex = Math.max(resolvedCopyIndex, copyCount + 1)
      }
      if (resolvedCopyIndex === 0) {
        seenOriginals.add(block.source_keyframe_id)
      } else {
        copyCounts.set(block.source_keyframe_id, resolvedCopyIndex)
      }
      const labelBase = `#${sourceKeyframe.label_number}`
      // Use user-set duration only if explicitly overridden, otherwise always use fresh default
      const freshDefault = defaultDurations.get(block.source_keyframe_id) ?? DEFAULT_LAST_DURATION
      const useDuration = block._userOverrideDuration === true
        ? (block.duration ?? freshDefault)
        : freshDefault
      const duration = Math.max(TIME_EPSILON, roundTime(useDuration))
      let sourceStart = roundTime(sourceKeyframe.time)
      if (isValidTimeLimit(clipStart) && sourceStart < Number(clipStart)) {
        sourceStart = roundTime(Number(clipStart))
      }
      let sourceEnd = roundTime(sourceStart + duration)
      let resolvedDuration = duration
      const originalIdx = sourceOrder.get(block.source_keyframe_id) ?? blockIndex
      const currentOriginalIdx = resolvedCopyIndex === 0
        ? (originalOrderMap.get(block.source_keyframe_id) ?? originalIdx)
        : originalIdx
      const isMoved = resolvedCopyIndex === 0 && currentOriginalIdx !== originalIdx

      return {
        ...block,
        instance_id: block.instance_id || `blk_${Date.now()}_${blockIndex}_${Math.random().toString(36).slice(2, 8)}`,
        source_keyframe_id: block.source_keyframe_id,
        label_base: labelBase,
        copy_index: resolvedCopyIndex,
        display_label: resolvedCopyIndex > 0 ? `${labelBase} copy-${resolvedCopyIndex}` : labelBase,
        source_start: sourceStart,
        duration: resolvedDuration,
        source_end: sourceEnd,
        audio_enabled: block.audio_enabled !== false,
        deleted: !!block.deleted,
        removed: !!block.removed,
        status: resolvedCopyIndex > 0 ? 'copied' : (isMoved ? 'moved' : 'original'),
      }
    })

  return withTimelineMetadata(refreshed)
}

export function buildOutputBlocks(sourceKeyframes = [], existingBlocks = [], options = {}) {
  const normalizedKeyframes = normalizeSourceKeyframes(sourceKeyframes)
  const sourceById = new Map(normalizedKeyframes.map((keyframe) => [keyframe.source_id, keyframe]))
  const defaultDurations = buildDefaultDurationMap(normalizedKeyframes, options.clipStart, options.clipEnd)
  const nextBlocks = []
  const seenOriginals = new Set()

    ; (Array.isArray(existingBlocks) ? existingBlocks : []).forEach((block) => {
      if (!block?.source_keyframe_id || !sourceById.has(block.source_keyframe_id)) return
      const freshDefault = defaultDurations.get(block.source_keyframe_id) ?? DEFAULT_LAST_DURATION
      const useDuration = block._userOverrideDuration === true
        ? (block.duration ?? freshDefault)
        : freshDefault
      nextBlocks.push({
        ...block,
        instance_id: block.instance_id || `blk_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
        duration: roundTime(useDuration),
        audio_enabled: block.audio_enabled !== false,
        deleted: !!block.deleted,
        removed: !!block.removed,
      })
      if (Number(block.copy_index || 0) === 0) {
        seenOriginals.add(block.source_keyframe_id)
      }
    })

  normalizedKeyframes.forEach((keyframe) => {
    if (seenOriginals.has(keyframe.source_id)) return
    nextBlocks.push({
      instance_id: `blk_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
      source_keyframe_id: keyframe.source_id,
      duration: defaultDurations.get(keyframe.source_id) ?? DEFAULT_LAST_DURATION,
      audio_enabled: true,
      deleted: false,
      removed: false,
      copy_index: 0,
      status: 'original',
    })
  })

  return refreshOutputBlocks(nextBlocks, normalizedKeyframes, options)
}

const moveItem = (items, fromIndex, toIndex) => {
  const next = [...items]
  const [item] = next.splice(fromIndex, 1)
  if (!item) return items
  const safeIndex = Math.max(0, Math.min(toIndex, next.length))
  next.splice(safeIndex, 0, item)
  return next
}

export function moveOutputBlock(blocks = [], blockId, insertIndex, sourceKeyframes = [], options = {}) {
  const currentIndex = blocks.findIndex((block) => block.instance_id === blockId)
  if (currentIndex < 0) return blocks
  const safeInsertIndex = Math.max(0, Math.min(insertIndex, blocks.length))
  const adjustedIndex = safeInsertIndex > currentIndex ? safeInsertIndex - 1 : safeInsertIndex
  return refreshOutputBlocks(moveItem(blocks, currentIndex, adjustedIndex), sourceKeyframes, options)
}

export function moveOutputBlockGroup(blocks = [], blockIds = [], insertIndex, sourceKeyframes = [], options = {}) {
  const normalizedIds = uniqueIds(blockIds)
  if (!normalizedIds.length) return blocks

  const selectedSet = new Set(normalizedIds)
  const selectedBlocks = blocks.filter((block) => selectedSet.has(block.instance_id))
  if (!selectedBlocks.length) return blocks

  const safeInsertIndex = Math.max(0, Math.min(insertIndex, blocks.length))
  const selectedBeforeInsert = blocks
    .slice(0, safeInsertIndex)
    .filter((block) => selectedSet.has(block.instance_id))
    .length
  const adjustedIndex = safeInsertIndex - selectedBeforeInsert
  const remaining = blocks.filter((block) => !selectedSet.has(block.instance_id))
  remaining.splice(Math.max(0, Math.min(adjustedIndex, remaining.length)), 0, ...selectedBlocks)
  return refreshOutputBlocks(remaining, sourceKeyframes, options)
}

export function duplicateOutputBlock(blocks = [], blockId, insertIndex, sourceKeyframes = [], options = {}) {
  const currentIndex = blocks.findIndex((block) => block.instance_id === blockId)
  if (currentIndex < 0) return { blocks, newBlockId: null }
  const sourceBlock = blocks[currentIndex]
  const nextCopyIndex = blocks
    .filter((block) => block.source_keyframe_id === sourceBlock.source_keyframe_id)
    .reduce((maxValue, block) => Math.max(maxValue, Number(block.copy_index || 0)), 0) + 1
  const safeInsertIndex = Math.max(0, Math.min(insertIndex, blocks.length))
  const next = [...blocks]
  const newBlockId = `blk_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
  next.splice(safeInsertIndex, 0, {
    ...sourceBlock,
    instance_id: newBlockId,
    copy_index: nextCopyIndex,
    deleted: false,
    removed: false,
    status: 'copied',
  })
  return {
    blocks: refreshOutputBlocks(next, sourceKeyframes, options),
    newBlockId,
  }
}

export function duplicateOutputBlockGroup(blocks = [], blockIds = [], insertIndex, sourceKeyframes = [], options = {}) {
  const normalizedIds = uniqueIds(blockIds)
  if (!normalizedIds.length) return { blocks, newBlockIds: [] }

  const selectedSet = new Set(normalizedIds)
  const selectedBlocks = blocks.filter((block) => selectedSet.has(block.instance_id))
  if (!selectedBlocks.length) return { blocks, newBlockIds: [] }

  const safeInsertIndex = Math.max(0, Math.min(insertIndex, blocks.length))
  const nextCopyIndexBySource = new Map()
  blocks.forEach((block) => {
    const sourceId = block.source_keyframe_id
    const currentMax = nextCopyIndexBySource.get(sourceId) || 0
    nextCopyIndexBySource.set(sourceId, Math.max(currentMax, Number(block.copy_index || 0)))
  })

  const newBlockIds = []
  const duplicates = selectedBlocks.map((block) => {
    const nextCopyIndex = (nextCopyIndexBySource.get(block.source_keyframe_id) || 0) + 1
    nextCopyIndexBySource.set(block.source_keyframe_id, nextCopyIndex)
    const instanceId = `blk_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
    newBlockIds.push(instanceId)
    return {
      ...block,
      instance_id: instanceId,
      copy_index: nextCopyIndex,
      deleted: false,
      removed: false,
      status: 'copied',
    }
  })

  const next = [...blocks]
  next.splice(safeInsertIndex, 0, ...duplicates)
  return {
    blocks: refreshOutputBlocks(next, sourceKeyframes, options),
    newBlockIds,
  }
}

export function updateOutputBlockDuration(blocks = [], blockId, duration, sourceKeyframes = [], options = {}) {
  const nextDuration = Math.max(TIME_EPSILON, roundTime(duration))
  const next = blocks.map((block) => (
    block.instance_id === blockId
      ? { ...block, duration: nextDuration, _userOverrideDuration: true }
      : block
  ))
  return refreshOutputBlocks(next, sourceKeyframes, options)
}

export function toggleOutputBlockAudio(blocks = [], blockId, nextValue, sourceKeyframes = [], options = {}) {
  const next = blocks.map((block) => (
    block.instance_id === blockId
      ? { ...block, audio_enabled: typeof nextValue === 'boolean' ? nextValue : !block.audio_enabled }
      : block
  ))
  return refreshOutputBlocks(next, sourceKeyframes, options)
}

export function toggleOutputBlockRemoved(blocks = [], blockId, nextValue, sourceKeyframes = [], options = {}) {
  const next = blocks.map((block) => (
    block.instance_id === blockId
      ? { ...block, removed: typeof nextValue === 'boolean' ? nextValue : !block.removed }
      : block
  ))
  return refreshOutputBlocks(next, sourceKeyframes, options)
}

export function setOutputBlockDeleted(blocks = [], blockId, nextValue, sourceKeyframes = [], options = {}) {
  const next = blocks.map((block) => (
    block.instance_id === blockId
      ? { ...block, deleted: typeof nextValue === 'boolean' ? nextValue : !block.deleted }
      : block
  ))
  return refreshOutputBlocks(next, sourceKeyframes, options)
}

export function restoreDeletedOutputBlocks(blocks = [], sourceKeyframes = [], options = {}) {
  const next = blocks.map((block) => ({ ...block, deleted: false }))
  return refreshOutputBlocks(next, sourceKeyframes, options)
}

export function deriveLegacyOutputBlocks(sourceKeyframes = [], removedIds = [], options = {}) {
  const normalized = normalizeSourceKeyframes(sourceKeyframes)
  const outputBlocks = buildOutputBlocks(normalized, [], options)
  const removedSet = new Set(removedIds || [])
  return outputBlocks.map((block, index) => ({
    ...block,
    removed: removedSet.has(`kf_${index}`) || removedSet.has(block.instance_id),
  }))
}

export function summarizeAudioForBlock(block, audioLevels = []) {
  if (!block) return null
  const overlaps = (Array.isArray(audioLevels) ? audioLevels : []).filter((level) => {
    const levelStart = Number(level.time)
    const levelEnd = Number(level.end_time)
    return levelEnd > block.source_start + TIME_EPSILON && levelStart < block.source_end - TIME_EPSILON
  })
  if (!overlaps.length) return null

  const categoryWeights = {}
  overlaps.forEach((level) => {
    const overlapStart = Math.max(block.source_start, Number(level.time))
    const overlapEnd = Math.min(block.source_end, Number(level.end_time))
    const overlap = Math.max(0, overlapEnd - overlapStart)
    const category = level.category || 'normal'
    categoryWeights[category] = (categoryWeights[category] || 0) + overlap
  })

  const dominant = Object.entries(categoryWeights)
    .sort((left, right) => right[1] - left[1])[0]

  return dominant ? {
    category: dominant[0],
    span: roundTime(dominant[1]),
  } : null
}

export { DEFAULT_LAST_DURATION, TIME_EPSILON, roundTime }
