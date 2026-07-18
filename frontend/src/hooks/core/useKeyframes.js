// ═══════════════════════════════════════════════════════════
// useKeyframes.js — Core Keyframe System Hook
// Ported from DynamicMode dyn_keyframe_core.js
// ═══════════════════════════════════════════════════════════
import { useCallback, useRef } from 'react'
import { getEasingFn } from '../../utils/math/easing'
import useAppStore from '../../store/useAppStore'

const KF_UNDO_MAX = 50
const KF_TIME_MATCH_EPSILON = 0.005

export default function useKeyframes() {
  const {
    dynKeyframes, setDynKeyframes, outputBlocks, setOutputBlocks, dynCropBox, setDynCropBox, dynCropBoxRef,
    videoRef, canvasRef, v5SmoothEnabled, v5EasingType,
    showToast, expandedKFActiveIdx, setExpandedKFActiveIdx
  } = useAppStore()

  const undoStackRef = useRef([])
  const redoStackRef = useRef([])
  const clipboardRef = useRef(null)
  const blockClipboardRef = useRef(null)

  const selectKeyframe = useCallback((idx) => {
    if (idx < 0 || idx >= dynKeyframes.length) return false
    const video = videoRef.current
    const keyframe = dynKeyframes[idx]
    setExpandedKFActiveIdx(idx)
    if (video) {
      video.pause()
      video.currentTime = keyframe.time
    }
    setDynCropBox({ ...keyframe.box })
    return true
  }, [dynKeyframes, videoRef, setExpandedKFActiveIdx, setDynCropBox])

  const pushUndo = useCallback(() => {
    undoStackRef.current.push({
      keyframes: JSON.parse(JSON.stringify(dynKeyframes)),
      outputBlocks: JSON.parse(JSON.stringify(outputBlocks)),
    })
    if (undoStackRef.current.length > KF_UNDO_MAX) undoStackRef.current.shift()
    redoStackRef.current.length = 0
  }, [dynKeyframes, outputBlocks])

  const undo = useCallback(() => {
    if (undoStackRef.current.length === 0) { showToast('Nothing to undo', 'info'); return }
    redoStackRef.current.push({
      keyframes: JSON.parse(JSON.stringify(dynKeyframes)),
      outputBlocks: JSON.parse(JSON.stringify(outputBlocks)),
    })
    const prev = undoStackRef.current.pop()
    setDynKeyframes(prev.keyframes || [])
    setOutputBlocks(prev.outputBlocks || [])
    showToast(`↩ Undo (${(prev.keyframes || []).length} KFs)`, 'info')
  }, [dynKeyframes, outputBlocks, setDynKeyframes, setOutputBlocks, showToast])

  const redo = useCallback(() => {
    if (redoStackRef.current.length === 0) { showToast('Nothing to redo', 'info'); return }
    undoStackRef.current.push({
      keyframes: JSON.parse(JSON.stringify(dynKeyframes)),
      outputBlocks: JSON.parse(JSON.stringify(outputBlocks)),
    })
    const next = redoStackRef.current.pop()
    setDynKeyframes(next.keyframes || [])
    setOutputBlocks(next.outputBlocks || [])
    showToast(`↪ Redo (${(next.keyframes || []).length} KFs)`, 'info')
  }, [dynKeyframes, outputBlocks, setDynKeyframes, setOutputBlocks, showToast])

  const addKeyframe = useCallback(() => {
    const video = videoRef.current
    // Always read latest crop box from ref to avoid stale closure
    const currentBox = dynCropBoxRef.current
    if (!currentBox) { showToast('⚠️ Crop box lagao pehle!', 'error'); return }
    if (!video || video.readyState < 2) { showToast('⚠️ Video load karo!', 'error'); return }
    pushUndo()

    const t = parseFloat(video.currentTime.toFixed(3))
    const box = { x: Math.round(currentBox.x), y: Math.round(currentBox.y), w: Math.round(currentBox.w), h: Math.round(currentBox.h) }

    let nextActiveIdx = -1
    setDynKeyframes(prev => {
      const kfList = [...prev]
      const existing = kfList.find(kf => Math.abs(kf.time - t) < KF_TIME_MATCH_EPSILON)
      if (existing) {
        if (existing.box.x === box.x && existing.box.y === box.y && existing.box.w === box.w && existing.box.h === box.h) {
          showToast('⚠️ Same position — already a keyframe here!', 'info')
          return prev
        }
        existing.box = box; existing.source = 'manual'
        showToast(`♦ KF @${t.toFixed(1)}s corrected [manual override]`, 'success')
      } else {
        if (kfList.length >= 200) { showToast('⚠️ Max 200 keyframes!', 'error'); return prev }
        kfList.push({ time: t, box, type: 'hold', source: 'manual' })
        showToast(`♦ Keyframe #${kfList.length} @${t.toFixed(1)}s added`, 'success')
      }
      kfList.sort((a, b) => a.time - b.time)
      nextActiveIdx = kfList.findIndex(kf => Math.abs(kf.time - t) < KF_TIME_MATCH_EPSILON)
      return kfList
    })
    if (nextActiveIdx >= 0) setExpandedKFActiveIdx(nextActiveIdx)
  }, [videoRef, dynCropBoxRef, pushUndo, setDynKeyframes, setExpandedKFActiveIdx, showToast])

  const deleteNearestKeyframe = useCallback(() => {
    if (dynKeyframes.length === 0) { showToast('No keyframes to delete', 'info'); return }
    pushUndo()
    const t = videoRef.current?.currentTime || 0
    let closest = 0, minDist = Infinity
    dynKeyframes.forEach((kf, i) => { const d = Math.abs(kf.time - t); if (d < minDist) { minDist = d; closest = i } })
    if (minDist < 5.0) {
      setDynKeyframes(prev => {
        const kfList = [...prev]
        const removed = kfList.splice(closest, 1)[0]
        showToast(`🗑 Keyframe @${removed.time.toFixed(1)}s deleted`, 'info')
        return kfList
      })
      if (expandedKFActiveIdx >= closest && expandedKFActiveIdx > 0) setExpandedKFActiveIdx(expandedKFActiveIdx - 1)
    } else showToast('No keyframe within 5s of current time', 'info')
  }, [dynKeyframes, videoRef, pushUndo, setDynKeyframes, showToast, expandedKFActiveIdx, setExpandedKFActiveIdx])

  const deleteKeyframeAt = useCallback((idx) => {
    if (idx < 0 || idx >= dynKeyframes.length) return false
    pushUndo()
    const removed = dynKeyframes[idx]
    setDynKeyframes(prev => prev.filter((_, keyframeIdx) => keyframeIdx !== idx))
    if (expandedKFActiveIdx === idx) {
      const nextIdx = dynKeyframes.length <= 1 ? -1 : Math.min(idx, dynKeyframes.length - 2)
      setExpandedKFActiveIdx(nextIdx)
    } else if (expandedKFActiveIdx > idx) {
      setExpandedKFActiveIdx(expandedKFActiveIdx - 1)
    }
    showToast(`🗑 Keyframe @${removed.time.toFixed(1)}s deleted`, 'info')
    return true
  }, [dynKeyframes, expandedKFActiveIdx, pushUndo, setDynKeyframes, setExpandedKFActiveIdx, showToast])

  const jumpToKeyframe = useCallback((dir) => {
    if (dynKeyframes.length === 0) { showToast('No keyframes to jump to', 'info'); return }
    const video = videoRef.current
    const t = video?.currentTime || 0
    if (dir === 'prev') {
      for (let i = dynKeyframes.length - 1; i >= 0; i--) {
        if (dynKeyframes[i].time < t - 0.05) {
          video.currentTime = dynKeyframes[i].time
          setDynCropBox({ ...dynKeyframes[i].box })
          showToast(`⏮ KF #${i + 1} @${dynKeyframes[i].time.toFixed(1)}s`, 'info')
          return
        }
      }
      showToast('No previous keyframe', 'info')
    } else {
      for (let i = 0; i < dynKeyframes.length; i++) {
        if (dynKeyframes[i].time > t + 0.05) {
          video.currentTime = dynKeyframes[i].time
          setDynCropBox({ ...dynKeyframes[i].box })
          showToast(`⏭ KF #${i + 1} @${dynKeyframes[i].time.toFixed(1)}s`, 'info')
          return
        }
      }
      showToast('No next keyframe', 'info')
    }
  }, [dynKeyframes, videoRef, setDynCropBox, showToast])

  const applyKeyframeAtTime = useCallback((t) => {
    if (dynKeyframes.length === 0) return null
    if (!v5SmoothEnabled) {
      let activeKF = null
      for (let i = dynKeyframes.length - 1; i >= 0; i--) {
        if (dynKeyframes[i].time <= t + 0.05) { activeKF = dynKeyframes[i]; break }
      }
      return activeKF ? { ...activeKF.box } : null
    }
    // V5 SMOOTH: eased interpolation
    let beforeIdx = -1
    for (let i = 0; i < dynKeyframes.length; i++) { if (dynKeyframes[i].time <= t) beforeIdx = i }
    const afterIdx = beforeIdx + 1
    if (beforeIdx < 0 && afterIdx < dynKeyframes.length) return { ...dynKeyframes[afterIdx].box }
    if (beforeIdx >= 0 && afterIdx >= dynKeyframes.length) return { ...dynKeyframes[beforeIdx].box }
    if (beforeIdx < 0) return null

    const kfBefore = dynKeyframes[beforeIdx]
    const kfAfter = dynKeyframes[afterIdx]
    const gap = kfAfter.time - kfBefore.time
    if (gap < 0.001) return { ...kfBefore.box }
    const rawRatio = Math.max(0, Math.min(1, (t - kfBefore.time) / gap))
    const easingFn = getEasingFn(v5EasingType)
    const r = easingFn(rawRatio)
    return {
      x: kfBefore.box.x + (kfAfter.box.x - kfBefore.box.x) * r,
      y: kfBefore.box.y + (kfAfter.box.y - kfBefore.box.y) * r,
      w: kfBefore.box.w + (kfAfter.box.w - kfBefore.box.w) * r,
      h: kfBefore.box.h + (kfAfter.box.h - kfBefore.box.h) * r
    }
  }, [dynKeyframes, v5SmoothEnabled, v5EasingType])

  const copyKeyframe = useCallback(() => {
    if (expandedKFActiveIdx >= 0 && expandedKFActiveIdx < dynKeyframes.length) {
      const kf = dynKeyframes[expandedKFActiveIdx]
      clipboardRef.current = { box: { ...kf.box }, source: kf.source || 'manual' }
      showToast(`📋 KF #${expandedKFActiveIdx + 1} copied @${kf.time.toFixed(1)}s`, 'info')
      return true
    }
    return false
  }, [dynKeyframes, expandedKFActiveIdx, showToast])

  const pasteKeyframe = useCallback(() => {
    if (!clipboardRef.current) { showToast('📋 Nothing to paste — Ctrl+C first', 'error'); return }
    pushUndo()
    const video = videoRef.current
    const t = parseFloat(video.currentTime.toFixed(3))
    let nextActiveIdx = -1
    setDynKeyframes(prev => {
      const kfList = [...prev]
      const existing = kfList.find(k => Math.abs(k.time - t) < KF_TIME_MATCH_EPSILON)
      if (existing) { existing.box = { ...clipboardRef.current.box }; existing.source = 'manual' }
      else { kfList.push({ time: t, box: { ...clipboardRef.current.box }, source: 'manual' }) }
      kfList.sort((a, b) => a.time - b.time)
      nextActiveIdx = kfList.findIndex(k => Math.abs(k.time - t) < KF_TIME_MATCH_EPSILON)
      return kfList
    })
    if (nextActiveIdx >= 0) setExpandedKFActiveIdx(nextActiveIdx)
    setDynCropBox({ ...clipboardRef.current.box })
    showToast(`📋 Pasted KF @${t.toFixed(1)}s`, 'success')
  }, [videoRef, pushUndo, setDynKeyframes, setExpandedKFActiveIdx, setDynCropBox, showToast])

  const copyKeyframeBlock = useCallback((startIdx, endIdx) => {
    if (dynKeyframes.length === 0) {
      showToast('📋 No keyframes to copy', 'error')
      return false
    }
    const safeStart = Math.max(0, Math.min(startIdx, endIdx))
    const safeEnd = Math.min(dynKeyframes.length - 1, Math.max(startIdx, endIdx))
    const block = dynKeyframes.slice(safeStart, safeEnd + 1)
    if (block.length === 0) {
      showToast('📋 Select a keyframe block first', 'error')
      return false
    }
    const baseTime = block[0].time
    blockClipboardRef.current = {
      startIdx: safeStart,
      endIdx: safeEnd,
      items: block.map((keyframe, offsetIdx) => ({
        offset: Math.round((keyframe.time - baseTime) * 1000) / 1000,
        box: { ...keyframe.box },
        source: keyframe.source || 'manual',
        originalTime: keyframe.time,
        originalIndex: safeStart + offsetIdx,
      })),
    }
    showToast(`📋 Copied ${block.length} KF block (${block[0].time.toFixed(1)}s → ${block[block.length - 1].time.toFixed(1)}s)`, 'info')
    return true
  }, [dynKeyframes, showToast])

  const pasteKeyframeBlock = useCallback(({ anchorTime, mode = 'duplicate' } = {}) => {
    if (!blockClipboardRef.current?.items?.length) {
      showToast('📋 No copied block — select and copy first', 'error')
      return { success: false }
    }

    const video = videoRef.current
    const baseTime = typeof anchorTime === 'number'
      ? anchorTime
      : parseFloat((video?.currentTime || 0).toFixed(3))

    const sourceItems = blockClipboardRef.current.items
    const newItems = sourceItems.map((item) => ({
      time: Math.round((baseTime + item.offset) * 1000) / 1000,
      box: { ...item.box },
      source: mode === 'move' ? item.source : 'manual',
    }))

    if (newItems.some((item) => item.time < 0)) {
      showToast('⚠️ Block cannot be moved before 0s', 'error')
      return { success: false }
    }

    const ignoredIndices = mode === 'move'
      ? new Set(sourceItems.map((item) => item.originalIndex))
      : new Set()

    const conflict = dynKeyframes.find((keyframe, idx) => (
      !ignoredIndices.has(idx) &&
      newItems.some((item) => Math.abs(item.time - keyframe.time) < KF_TIME_MATCH_EPSILON)
    ))

    if (conflict) {
      showToast(`⚠️ KF already exists near ${conflict.time.toFixed(2)}s`, 'error')
      return { success: false }
    }

    pushUndo()

    let insertedTimes = []
    let nextActiveIdx = -1
    setDynKeyframes(prev => {
      const baseList = mode === 'move'
        ? prev.filter((_, idx) => !ignoredIndices.has(idx))
        : [...prev]
      const merged = [...baseList, ...newItems]
      merged.sort((a, b) => a.time - b.time)
      insertedTimes = newItems.map((item) => item.time)
      nextActiveIdx = merged.findIndex((keyframe) => Math.abs(keyframe.time - newItems[0].time) < 0.001)
      return merged
    })

    if (nextActiveIdx >= 0) setExpandedKFActiveIdx(nextActiveIdx)
    if (video) {
      video.pause()
      video.currentTime = newItems[0].time
    }
    setDynCropBox({ ...newItems[0].box })
    showToast(
      mode === 'move'
        ? `↔ Moved ${newItems.length} KFs to ${newItems[0].time.toFixed(1)}s`
        : `📋 Pasted ${newItems.length} KFs @${newItems[0].time.toFixed(1)}s`,
      'success'
    )
    return { success: true, insertedTimes, activeIndex: nextActiveIdx }
  }, [dynKeyframes, pushUndo, setDynKeyframes, setExpandedKFActiveIdx, setDynCropBox, showToast, videoRef])

  return {
    addKeyframe, deleteNearestKeyframe, jumpToKeyframe,
    applyKeyframeAtTime, pushUndo, undo, redo,
    copyKeyframe, pasteKeyframe, clipboardRef,
    copyKeyframeBlock, pasteKeyframeBlock, blockClipboardRef,
    selectKeyframe, deleteKeyframeAt
  }
}
