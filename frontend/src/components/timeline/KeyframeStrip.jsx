import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  buildOutputBlocks,
  duplicateOutputBlock,
  duplicateOutputBlockGroup,
  moveOutputBlock,
  moveOutputBlockGroup,
  restoreDeletedOutputBlocks,
  setOutputBlockDeleted,
  summarizeAudioForBlock,
  toggleOutputBlockAudio,
  updateOutputBlockDuration,
} from '../../utils/state/outputBlocks'
import { formatTimePrecise } from '../../utils/state/dynUtils'

import useAppStore from '../../store/useAppStore'

const BLOCK_TIME_EPSILON = 0.005

export default function KeyframeStrip({
  kfActions,
  interval,
  setInterval,
  audioLevels = [],
  previewActive = false,
  onTogglePreview = () => {},
}) {
  const {
    dynKeyframes, setDynKeyframes,
    setDynCropBox,
    outputBlocks, setOutputBlocks,
    activeOutputBlockId, setActiveOutputBlockId,
    expandedKFVisible, setExpandedKFVisible,
    expandedKFActiveIdx, setExpandedKFActiveIdx,
    videoRef, startTime, endTime, showToast
  } = useAppStore()

  const {
    pushUndo,
    selectKeyframe,
  } = kfActions

  const stripRef = useRef(null)
  const [selectedBlockIds, setSelectedBlockIds] = useState([])
  const [selectionAnchorId, setSelectionAnchorId] = useState(null)
  // Copy/Move Target Mode state: { mode: 'copy'|'move', sourceIds: string[] } | null
  const [actionMode, setActionMode] = useState(null)

  const blockOptions = useMemo(() => ({
    clipStart: startTime === '' ? null : Number(startTime),
    clipEnd: endTime === '' ? null : Number(endTime),
  }), [endTime, startTime])

  const ensureBlocks = useCallback(() => {
    if (!outputBlocks.length && dynKeyframes.length) {
      setOutputBlocks(buildOutputBlocks(dynKeyframes, [], blockOptions))
    }
  }, [blockOptions, dynKeyframes, outputBlocks.length, setOutputBlocks])

  const visibleBlockEntries = useMemo(() => outputBlocks.reduce((acc, block, fullIndex) => {
    if (!block.deleted) {
      acc.push({ block, fullIndex })
    }
    return acc
  }, []), [outputBlocks])

  const visibleBlocks = useMemo(
    () => visibleBlockEntries.map((entry) => entry.block),
    [visibleBlockEntries]
  )
  const visibleIndexById = useMemo(
    () => new Map(visibleBlocks.map((block, index) => [block.instance_id, index])),
    [visibleBlocks]
  )
  const selectedBlockSet = useMemo(() => new Set(selectedBlockIds), [selectedBlockIds])
  const selectedVisibleBlocks = useMemo(
    () => visibleBlocks.filter((block) => selectedBlockSet.has(block.instance_id)),
    [selectedBlockSet, visibleBlocks]
  )

  const hiddenCount = outputBlocks.length - visibleBlocks.length

  const getFullInsertIndex = useCallback((visibleGapIndex) => {
    if (visibleGapIndex <= 0) {
      return visibleBlockEntries[0]?.fullIndex ?? outputBlocks.length
    }
    if (visibleGapIndex >= visibleBlockEntries.length) {
      return outputBlocks.length
    }
    return visibleBlockEntries[visibleGapIndex].fullIndex
  }, [outputBlocks.length, visibleBlockEntries])

  const focusBlockSource = useCallback((blockId) => {
    const block = outputBlocks.find((item) => item.instance_id === blockId)
    if (!block) return false
    const sourceIndex = dynKeyframes.findIndex((keyframe) => keyframe.source_id === block.source_keyframe_id)
    setActiveOutputBlockId(blockId)
    if (sourceIndex >= 0) {
      selectKeyframe(sourceIndex)
      return true
    }
    return false
  }, [dynKeyframes, outputBlocks, selectKeyframe, setActiveOutputBlockId])

  const selectBlock = useCallback((blockId, { multi = false, range = false } = {}) => {
    const block = outputBlocks.find((item) => item.instance_id === blockId)
    if (!block) return false

    if (range && selectionAnchorId && visibleIndexById.has(selectionAnchorId) && visibleIndexById.has(blockId)) {
      const startIdx = visibleIndexById.get(selectionAnchorId)
      const endIdx = visibleIndexById.get(blockId)
      const [from, to] = startIdx <= endIdx ? [startIdx, endIdx] : [endIdx, startIdx]
      setSelectedBlockIds(visibleBlocks.slice(from, to + 1).map((item) => item.instance_id))
    } else if (multi) {
      setSelectedBlockIds((prev) => (
        prev.includes(blockId)
          ? prev.filter((id) => id !== blockId)
          : [...prev, blockId]
      ))
      setSelectionAnchorId(blockId)
    } else {
      setSelectedBlockIds([blockId])
      setSelectionAnchorId(blockId)
    }

    return focusBlockSource(blockId)
  }, [focusBlockSource, outputBlocks, selectionAnchorId, visibleBlocks, visibleIndexById])

  const getDragBlockIds = useCallback((blockId) => {
    if (selectedBlockSet.has(blockId)) {
      return selectedVisibleBlocks.map((block) => block.instance_id)
    }
    return [blockId]
  }, [selectedBlockSet, selectedVisibleBlocks])

  const getInsertIndexAfterSelection = useCallback((blockIds) => {
    const idSet = new Set(blockIds)
    const lastVisibleIndex = visibleBlockEntries.reduce((lastIndex, entry, entryIndex) => (
      idSet.has(entry.block.instance_id) ? entryIndex : lastIndex
    ), -1)
    return getFullInsertIndex(lastVisibleIndex + 1)
  }, [getFullInsertIndex, visibleBlockEntries])

  const navigateKF = useCallback((dir) => {
    if (dynKeyframes.length === 0) return
    const nextIdx = Math.max(0, Math.min(
      dynKeyframes.length - 1,
      expandedKFActiveIdx < 0 ? 0 : expandedKFActiveIdx + dir
    ))
    selectKeyframe(nextIdx)
    const nextSourceId = dynKeyframes[nextIdx]?.source_id
    const nextBlock = outputBlocks.find((block) => !block.deleted && block.source_keyframe_id === nextSourceId && block.copy_index === 0)
      || outputBlocks.find((block) => !block.deleted && block.source_keyframe_id === nextSourceId)
    if (nextBlock) setActiveOutputBlockId(nextBlock.instance_id)
  }, [dynKeyframes, expandedKFActiveIdx, outputBlocks, selectKeyframe, setActiveOutputBlockId])

  const fillBetween = useCallback(() => {
    if (dynKeyframes.length < 2) {
      showToast('At least 2 keyframes needed', 'error')
      return
    }
    if (expandedKFActiveIdx < 0 || expandedKFActiveIdx >= dynKeyframes.length - 1) {
      showToast('Select a keyframe before Fill', 'error')
      return
    }
    const step = Math.max(0.01, Number(interval) || 0.5)
    const from = dynKeyframes[expandedKFActiveIdx]
    const to = dynKeyframes[expandedKFActiveIdx + 1]
    const gap = to.time - from.time
    if (gap <= step) {
      showToast('Gap too small for fill', 'error')
      return
    }

    const startLabel = dynKeyframes.reduce((maxValue, keyframe) => Math.max(maxValue, Number(keyframe.label_number) || 0), 0) + 1
    let labelCounter = startLabel
    const inserts = []
    for (let t = from.time + step; t < to.time - 0.01; t += step) {
      const ratio = (t - from.time) / gap
      inserts.push({
        time: Math.round(t * 1000) / 1000,
        box: {
          x: Math.round(from.box.x + (to.box.x - from.box.x) * ratio),
          y: Math.round(from.box.y + (to.box.y - from.box.y) * ratio),
          w: Math.round(from.box.w + (to.box.w - from.box.w) * ratio),
          h: Math.round(from.box.h + (to.box.h - from.box.h) * ratio),
        },
        source: 'fill',
        source_id: `src_${Date.now()}_${labelCounter}`,
        label_number: labelCounter++,
      })
    }

    if (!inserts.length) {
      showToast('No room to fill', 'error')
      return
    }

    pushUndo()
    setDynKeyframes(prev => {
      const next = [...prev]
      next.splice(expandedKFActiveIdx + 1, 0, ...inserts)
      return next
    })
    showToast(`Filled ${inserts.length} KFs (${step.toFixed(3).replace(/0+$/, '').replace(/\.$/, '')}s gap)`, 'success')
  }, [dynKeyframes, expandedKFActiveIdx, interval, pushUndo, setDynKeyframes, showToast])

  const addNext = useCallback(() => {
    if (!dynKeyframes.length) {
      showToast('No keyframes yet', 'error')
      return
    }
    const step = Math.max(0.01, Number(interval) || 0.5)
    const idx = expandedKFActiveIdx < 0 ? dynKeyframes.length - 1 : expandedKFActiveIdx
    const activeKF = dynKeyframes[idx]
    const newTime = Math.round((activeKF.time + step) * 1000) / 1000
    const existing = dynKeyframes.find((keyframe) => Math.abs(keyframe.time - newTime) < BLOCK_TIME_EPSILON)
    if (existing) {
      showToast(`KF already exists near ${formatTimePrecise(newTime)}`, 'error')
      return
    }

    pushUndo()
    const nextLabel = dynKeyframes.reduce((maxValue, keyframe) => Math.max(maxValue, Number(keyframe.label_number) || 0), 0) + 1
    const newKF = {
      time: newTime,
      box: { ...activeKF.box },
      source: 'manual',
      source_id: `src_${Date.now()}_${nextLabel}`,
      label_number: nextLabel,
    }
    let nextSelectionIdx = idx + 1
    setDynKeyframes(prev => {
      const next = [...prev, newKF].sort((a, b) => a.time - b.time)
      const newIdx = next.findIndex((keyframe) => keyframe.source_id === newKF.source_id)
      nextSelectionIdx = newIdx
      setExpandedKFActiveIdx(newIdx)
      return next
    })
    const video = videoRef.current
    if (video) {
      video.pause()
      video.currentTime = newTime
    }
    setDynCropBox({ ...newKF.box })
    showToast(`+KF added @${formatTimePrecise(newTime)}`, 'success')
  }, [dynKeyframes, expandedKFActiveIdx, interval, pushUndo, setDynCropBox, setDynKeyframes, setExpandedKFActiveIdx, showToast, videoRef])

  const handleDuplicate = useCallback((blockIds, insertIndex) => {
    const ids = [...new Set(Array.isArray(blockIds) ? blockIds : [blockIds].filter(Boolean))]
    if (!ids.length) return
    pushUndo()
    let nextBlockIds = []
    setOutputBlocks((prev) => {
      if (ids.length > 1) {
        const result = duplicateOutputBlockGroup(prev, ids, insertIndex, dynKeyframes, blockOptions)
        nextBlockIds = result.newBlockIds
        return result.blocks
      }
      const result = duplicateOutputBlock(prev, ids[0], insertIndex, dynKeyframes, blockOptions)
      nextBlockIds = result.newBlockId ? [result.newBlockId] : []
      return result.blocks
    })
    if (nextBlockIds.length) {
      setSelectedBlockIds(nextBlockIds)
      setSelectionAnchorId(nextBlockIds[nextBlockIds.length - 1])
      setActiveOutputBlockId(nextBlockIds[0])
      showToast(nextBlockIds.length > 1 ? `${nextBlockIds.length} blocks copied` : 'Block copied', 'success')
    }
  }, [blockOptions, dynKeyframes, pushUndo, setActiveOutputBlockId, setOutputBlocks, showToast])

  const handleMove = useCallback((blockIds, insertIndex) => {
    const ids = [...new Set(Array.isArray(blockIds) ? blockIds : [blockIds].filter(Boolean))]
    if (!ids.length) return
    pushUndo()
    setOutputBlocks((prev) => (
      ids.length > 1
        ? moveOutputBlockGroup(prev, ids, insertIndex, dynKeyframes, blockOptions)
        : moveOutputBlock(prev, ids[0], insertIndex, dynKeyframes, blockOptions)
    ))
    setSelectedBlockIds(ids)
    setSelectionAnchorId(ids[ids.length - 1])
    setActiveOutputBlockId(ids[0])
    showToast(ids.length > 1 ? `${ids.length} blocks moved` : 'Block moved', 'success')
  }, [blockOptions, dynKeyframes, pushUndo, setActiveOutputBlockId, setOutputBlocks, showToast])

  const handleDurationChange = useCallback((blockId, rawValue) => {
    const duration = Number(rawValue)
    if (!Number.isFinite(duration) || duration <= 0) return
    setOutputBlocks((prev) => updateOutputBlockDuration(prev, blockId, duration, dynKeyframes, blockOptions))
  }, [blockOptions, dynKeyframes, setOutputBlocks])

  const handleAudioToggle = useCallback((blockId, nextValue) => {
    setOutputBlocks((prev) => toggleOutputBlockAudio(prev, blockId, nextValue, dynKeyframes, blockOptions))
  }, [blockOptions, dynKeyframes, setOutputBlocks])

  const handleDeleteBlock = useCallback((blockId) => {
    const visibleIndex = visibleBlocks.findIndex((block) => block.instance_id === blockId)
    if (visibleIndex < 0) return
    pushUndo()
    setOutputBlocks((prev) => setOutputBlockDeleted(prev, blockId, true, dynKeyframes, blockOptions))
    if (activeOutputBlockId === blockId) {
      const fallback = visibleBlocks[visibleIndex + 1] || visibleBlocks[visibleIndex - 1] || null
      setActiveOutputBlockId(fallback?.instance_id || null)
    }
    showToast('Block hidden from lane/export', 'info')
  }, [activeOutputBlockId, blockOptions, dynKeyframes, pushUndo, setActiveOutputBlockId, setOutputBlocks, showToast, visibleBlocks])

  const handleRestoreHidden = useCallback(() => {
    if (hiddenCount === 0) return
    pushUndo()
    setOutputBlocks((prev) => restoreDeletedOutputBlocks(prev, dynKeyframes, blockOptions))
    showToast(`Restored ${hiddenCount} hidden block${hiddenCount === 1 ? '' : 's'}`, 'success')
  }, [blockOptions, dynKeyframes, hiddenCount, pushUndo, setOutputBlocks, showToast])

  // ═══ COPY/MOVE TARGET MODE ═══
  const enterActionMode = useCallback((mode, blockId) => {
    const ids = selectedBlockSet.has(blockId) && selectedBlockIds.length > 1
      ? [...selectedBlockIds]
      : [blockId]
    setActionMode({ mode, sourceIds: ids })
    showToast(
      `${mode === 'copy' ? '📋 Copy' : '✂️ Move'} mode — click "Paste ▶" on any block to place ${ids.length > 1 ? `${ids.length} blocks` : 'block'}. Esc to cancel.`,
      'info'
    )
  }, [selectedBlockIds, selectedBlockSet, showToast])

  const exitActionMode = useCallback(() => {
    setActionMode(null)
  }, [])

  const handlePasteAfter = useCallback((targetBlockId) => {
    if (!actionMode) return
    const targetVisibleIndex = visibleBlocks.findIndex(b => b.instance_id === targetBlockId)
    if (targetVisibleIndex < 0) return
    const insertIndex = getFullInsertIndex(targetVisibleIndex + 1)
    if (actionMode.mode === 'copy') {
      handleDuplicate(actionMode.sourceIds, insertIndex)
    } else {
      handleMove(actionMode.sourceIds, insertIndex)
      exitActionMode() // Move is one-shot
    }
  }, [actionMode, visibleBlocks, getFullInsertIndex, handleDuplicate, handleMove, exitActionMode])

  const handlePasteBefore = useCallback((targetBlockId) => {
    if (!actionMode) return
    const targetVisibleIndex = visibleBlocks.findIndex(b => b.instance_id === targetBlockId)
    if (targetVisibleIndex < 0) return
    const insertIndex = getFullInsertIndex(targetVisibleIndex) // Notice NO +1
    if (actionMode.mode === 'copy') {
      handleDuplicate(actionMode.sourceIds, insertIndex)
    } else {
      handleMove(actionMode.sourceIds, insertIndex)
      exitActionMode()
    }
  }, [actionMode, visibleBlocks, getFullInsertIndex, handleDuplicate, handleMove, exitActionMode])

  // Escape key to exit action mode
  useEffect(() => {
    if (!actionMode) return
    const onKey = (e) => {
      if (e.key === 'Escape') {
        exitActionMode()
        showToast('Action mode cancelled', 'info')
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [actionMode, exitActionMode, showToast])

  useEffect(() => {
    ensureBlocks()
  }, [ensureBlocks])

  useEffect(() => {
    if (!visibleBlocks.length) {
      setActiveOutputBlockId(null)
      return
    }
    if (!activeOutputBlockId || !visibleBlocks.some((block) => block.instance_id === activeOutputBlockId)) {
      setActiveOutputBlockId(visibleBlocks[0].instance_id)
    }
  }, [activeOutputBlockId, setActiveOutputBlockId, visibleBlocks])

  useEffect(() => {
    const visibleIds = new Set(visibleBlocks.map((block) => block.instance_id))
    setSelectedBlockIds((prev) => {
      const next = prev.filter((id) => visibleIds.has(id))
      return next.length === prev.length && next.every((value, index) => value === prev[index]) ? prev : next
    })
    setSelectionAnchorId((prev) => (prev && visibleIds.has(prev) ? prev : null))
  }, [visibleBlocks])

  useEffect(() => {
    if (!activeOutputBlockId || !stripRef.current) return
    const activeEl = stripRef.current.querySelector(`[data-block-id="${activeOutputBlockId}"]`)
    if (activeEl) {
      activeEl.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' })
    }
  }, [activeOutputBlockId])

  useEffect(() => {
    const el = stripRef.current
    if (!el) return

    const handleNativeWheel = (e) => {
      // Only intercept true vertical scroll events (mouse wheels)
      if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) {
        e.preventDefault() // Non-passive listener successfully stops the page from scrolling
        // Add a slight multiplier for standard mice, but preserve trackpad smoothness
        const amount = Math.abs(e.deltaY) < 50 ? e.deltaY : e.deltaY * 0.8
        el.scrollLeft += amount
      }
      // Horizontal scrolling (touchpad swipe left/right) is ignored here
      // so the browser can NATURALLY smoothly scroll the overflow-x container!
    }

    // Must be { passive: false } to guarantee e.preventDefault() blocks the window scroll
    el.addEventListener('wheel', handleNativeWheel, { passive: false })
    return () => el.removeEventListener('wheel', handleNativeWheel)
  }, [])

  if (!expandedKFVisible) return null

  return (
    <div className="dyn-kf-expanded-wrap">
      <div className="kf-strip-controls">
        <button className="btn-sm" onClick={() => navigateKF(-1)} title="Previous keyframe">Prev</button>
        <span className="kf-strip-info">
          {expandedKFActiveIdx >= 0 ? `${expandedKFActiveIdx + 1}/${dynKeyframes.length}` : `0/${dynKeyframes.length}`}
        </span>
        <button className="btn-sm" onClick={() => navigateKF(1)} title="Next keyframe">Next</button>
        <label className="kf-inline-input compact" title="Gap used only for Fill and +KF">
          <span>KF Gap</span>
          <input
            type="number"
            className="input-sm"
            value={interval}
            onChange={(event) => setInterval(Math.max(0.01, parseFloat(event.target.value) || 0.5))}
            step="0.01"
            min="0.01"
            max="10"
          />
        </label>
        <button className="btn-sm" onClick={fillBetween} title="Fill between active and next keyframe">Fill</button>
        <button className="btn-sm" onClick={addNext} title="Add next keyframe using interval">+KF</button>
        <button
          className={`btn-sm${previewActive ? ' previewing' : ''}`}
          onClick={onTogglePreview}
          title="Preview the current lane order in the preview canvas"
        >
          {previewActive ? 'Stop Preview' : 'Order Preview'}
        </button>
        <span className="kf-strip-info">Blocks {visibleBlocks.length}</span>
        {selectedBlockIds.length > 0 && (
          <>
            <span className="kf-strip-info">Sel {selectedBlockIds.length}</span>
            <button
              className="btn-sm"
              onClick={() => {
                enterActionMode('copy', selectedBlockIds[0])
              }}
              title="Copy the selected blocks to another position"
            >
              Copy Sel
            </button>
            <button
              className="btn-sm"
              onClick={() => setSelectedBlockIds([])}
              title="Clear the current block selection"
            >
              Clear Sel
            </button>
          </>
        )}
        {hiddenCount > 0 && (
          <>
            <span className="kf-strip-info">Hidden {hiddenCount}</span>
            <button className="btn-sm" onClick={handleRestoreHidden} title="Restore hidden blocks back into the lane">
              Restore Hidden
            </button>
          </>
        )}
        <span className="kf-strip-hint">{actionMode ? `${actionMode.mode === 'copy' ? '📋 COPY' : '✂️ MOVE'} mode active — click "Paste ▶" to place, Esc to cancel` : 'Ctrl/Cmd+click = multi-select, Shift+click = range'}</span>
        {actionMode && (
          <button className="btn-sm" style={{ borderColor: 'rgba(0,255,136,.5)', color: '#00ff88' }} onClick={exitActionMode} title="Exit paste mode (Esc)">✓ Done</button>
        )}
        <button className="btn-sm danger" onClick={() => { exitActionMode(); setExpandedKFVisible(false) }} title="Hide strip">Close</button>
      </div>

      <div className="dyn-kf-expanded" ref={stripRef}>
        {visibleBlocks.length === 0 ? (
          <span className="kf-empty">No keyframes yet</span>
        ) : (
          <>
            {Array.from({ length: visibleBlocks.length + 1 }, (_, gapIndex) => (
              <React.Fragment key={`gap-${gapIndex}`}>
                <div className="kf-gap" />
                {gapIndex < visibleBlocks.length && (() => {
                  const block = visibleBlocks[gapIndex]
                  const isActive = block.instance_id === activeOutputBlockId
                  const isSelected = selectedBlockSet.has(block.instance_id)
                  const audioSummary = summarizeAudioForBlock(block, audioLevels)
                  const blockSelection = getDragBlockIds(block.instance_id)
                  const blockSelectionInsertIndex = getInsertIndexAfterSelection(blockSelection)
                  return (
                    <div
                      key={block.instance_id}
                      data-block-id={block.instance_id}
                      className={`kf-block-card${isActive ? ' kf-active' : ''}${isSelected ? ' kf-selected' : ''}${block.removed ? ' removed' : ''}`}
                      onClick={(event) => {
                        selectBlock(block.instance_id, {
                          multi: event.ctrlKey || event.metaKey,
                          range: event.shiftKey,
                        })
                      }}
                      onContextMenu={(event) => {
                        event.preventDefault()
                        handleDeleteBlock(block.instance_id)
                      }}
                      title={`${block.display_label} | source ${formatTimePrecise(block.source_start)} -> ${formatTimePrecise(block.source_end)} | output ${formatTimePrecise(block.timeline_start)} -> ${formatTimePrecise(block.timeline_end)} | right-click or x = hide this block only`}
                    >
                      <div className="kf-block-head">
                        <span className="kf-block-title">{block.display_label}</span>
                        <div className="kf-block-badges">
                          {isSelected && <span className="kf-badge selected">Selected</span>}
                          {block.status === 'moved' && <span className="kf-badge moved">Moved</span>}
                          {block.status === 'copied' && <span className="kf-badge copied">Copy</span>}
                          <button
                            type="button"
                            className="kf-del"
                            onClick={(event) => {
                              event.stopPropagation()
                              handleDeleteBlock(block.instance_id)
                            }}
                            title="Hide this block only (source keyframe stays)"
                          >
                            x
                          </button>
                        </div>
                      </div>
                      <div className="kf-block-meta">
                        <span>Src {formatTimePrecise(block.source_start)} → {formatTimePrecise(block.source_end)}</span>
                      </div>
                      <div className="kf-block-meta secondary">
                        <span>Out {formatTimePrecise(block.timeline_start)} → {formatTimePrecise(block.timeline_end)}</span>
                      </div>
                      <div className="kf-block-actions">
                        <label className="kf-inline-input">
                          <span>Len (s)</span>
                          <input
                            type="number"
                            min="0.01"
                            step="0.01"
                            value={block.duration}
                            onClick={(event) => event.stopPropagation()}
                            onChange={(event) => handleDurationChange(block.instance_id, event.target.value)}
                          />
                        </label>
                        <button
                          type="button"
                          className={`btn-sm mini${block.audio_enabled ? ' on' : ''}`}
                          onClick={(event) => {
                            event.stopPropagation()
                            handleAudioToggle(block.instance_id, !block.audio_enabled)
                          }}
                          title="Toggle audio for this block"
                        >
                          {block.audio_enabled ? 'Audio On' : 'Muted'}
                        </button>
                        {actionMode && gapIndex === 0 && (
                          <button
                            type="button"
                            className="btn-sm mini"
                            onClick={(event) => {
                              event.stopPropagation()
                              handlePasteBefore(block.instance_id)
                            }}
                            title={`Paste ${actionMode.mode} BEFORE the first block`}
                            style={{
                              borderColor: actionMode.mode === 'copy' ? 'rgba(0,255,136,.5)' : 'rgba(59,130,246,.5)',
                              color: actionMode.mode === 'copy' ? '#00ff88' : '#93c5fd',
                              fontWeight: 700,
                              marginRight: '4px',
                              animation: 'warningPulse 1.5s ease infinite',
                            }}
                          >
                            ◀ First
                          </button>
                        )}
                        {!actionMode ? (
                          <>
                            <button
                              type="button"
                              className="btn-sm mini"
                              onClick={(event) => {
                                event.stopPropagation()
                                enterActionMode('copy', block.instance_id)
                              }}
                              title="Enter Copy mode — then click Paste on target block"
                              style={{ fontWeight: 700 }}
                            >C</button>
                            <button
                              type="button"
                              className="btn-sm mini"
                              onClick={(event) => {
                                event.stopPropagation()
                                enterActionMode('move', block.instance_id)
                              }}
                              title="Enter Move mode — then click Paste on target block"
                              style={{ fontWeight: 700 }}
                            >M</button>
                          </>
                        ) : (
                          <button
                            type="button"
                            className="btn-sm mini"
                            onClick={(event) => {
                              event.stopPropagation()
                              handlePasteAfter(block.instance_id)
                            }}
                            title={`${actionMode.mode === 'copy' ? 'Copy' : 'Move'} block(s) after this one`}
                            style={{
                              borderColor: actionMode.mode === 'copy' ? 'rgba(0,255,136,.5)' : 'rgba(59,130,246,.5)',
                              color: actionMode.mode === 'copy' ? '#00ff88' : '#93c5fd',
                              fontWeight: 700,
                              animation: 'warningPulse 1.5s ease infinite',
                            }}
                          >
                            Paste ▶
                          </button>
                        )}
                      </div>
                      {audioSummary && (
                        <div className={`kf-audio-summary ${audioSummary.category}`}>
                          Audio: {audioSummary.category} ({audioSummary.span.toFixed(2)}s)
                        </div>
                      )}
                    </div>
                  )
                })()}
              </React.Fragment>
            ))}
          </>
        )}
      </div>
    </div>
  )
}
