// ═══════════════════════════════════════════════════════════
// useKeyboard.js — Keyboard Shortcuts
// Ported from DynamicMode dyn_keyboard.js
// ═══════════════════════════════════════════════════════════
import { useEffect, useCallback } from 'react'
import { clampBox, MIN_BOX_DIM, createDefaultBox } from '../../utils/video/cropBox'
import { recalcBoxForAspect } from '../../utils/video/aspectZoom'
import { smartAddKeyframe } from '../../utils/ai/smartKf'
import useAppStore from '../../store/useAppStore'

export default function useKeyboard(kfActions) {
  const {
    currentMode, videoRef, canvasRef, dynCropBox, setDynCropBox, dynCropBoxRef,
    dynAspect, setDynAspect, dynCropEnabled, seekAmount, nudgeStep,
    startTime, setStartTime, endTime, setEndTime, dynKeyframes, setDynKeyframes,
    showToast, setIsPlaying, sceneCuts
  } = useAppStore()

  const {
    addKeyframe, deleteNearestKeyframe, jumpToKeyframe,
    undo, redo, copyKeyframe, pasteKeyframe, pushUndo
  } = kfActions

  const handleKeyDown = useCallback((e) => {
    if (currentMode !== 'dynamic') return
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT' || e.target.tagName === 'TEXTAREA') return
    const video = videoRef.current
    const canvas = canvasRef.current

    // Ctrl+C = Copy
    if (e.ctrlKey && (e.key === 'c' || e.key === 'C') && !e.shiftKey) { e.preventDefault(); copyKeyframe(); return }
    // Ctrl+V = Paste
    if (e.ctrlKey && (e.key === 'v' || e.key === 'V') && !e.shiftKey) { e.preventDefault(); pasteKeyframe(); return }
    // Ctrl+Z = Undo
    if (e.ctrlKey && (e.key === 'z' || e.key === 'Z') && !e.shiftKey) { e.preventDefault(); undo(); return }
    // Ctrl+Shift+Z = Redo
    if (e.ctrlKey && e.shiftKey && (e.key === 'z' || e.key === 'Z')) { e.preventDefault(); redo(); return }

    // J = Set Start
    if ((e.key === 'j' || e.key === 'J') && !e.ctrlKey) {
      e.preventDefault()
      if (video) { setStartTime(video.currentTime.toFixed(3)); showToast(`▶ Start set to ${video.currentTime.toFixed(1)}s`, 'success') }
      return
    }
    // K = Set End
    if ((e.key === 'k' || e.key === 'K') && !e.ctrlKey) {
      e.preventDefault()
      if (video) { setEndTime(video.currentTime.toFixed(3)); showToast(`⏸ End set to ${video.currentTime.toFixed(1)}s`, 'success') }
      return
    }

    // Q = Seek back, E = Seek forward
    if (e.key === 'q' || e.key === 'Q') { e.preventDefault(); if (video) video.currentTime = Math.max(0, video.currentTime - seekAmount); return }
    if (e.key === 'e' || e.key === 'E') { e.preventDefault(); if (video) video.currentTime = Math.min(video.duration || 0, video.currentTime + seekAmount); return }

    // S = Smart add
    if (e.key === 's' || e.key === 'S') {
      e.preventDefault()
      // Read latest crop box from ref to avoid stale closure
      const currentBox = dynCropBoxRef.current
      if (!currentBox || !video || video.readyState < 2) { showToast('⚠️ Video or crop box not ready', 'error'); return }
      pushUndo()
      const result = smartAddKeyframe(dynKeyframes, video.currentTime, currentBox)
      setDynKeyframes(result.keyframes)
      if (result.removedCount > 0) showToast(`✂️ ${result.removedCount} bad AI KF removed @${video.currentTime.toFixed(1)}s`, 'success')
      else showToast(`♦ Manual KF @${video.currentTime.toFixed(1)}s set`, 'success')
      return
    }

    // D = Delete, Delete/Backspace
    if (e.key === 'd' || e.key === 'D' || e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); deleteNearestKeyframe(); return }

    // Space = Play/Pause
    if (e.key === ' ' && !e.shiftKey) {
      e.preventDefault()
      if (video) { if (video.paused) { video.play(); setIsPlaying(true) } else { video.pause(); setIsPlaying(false) } }
      return
    }

    // , . = prev/next KF
    if (e.key === ',') { e.preventDefault(); jumpToKeyframe('prev'); return }
    if (e.key === '.') { e.preventDefault(); jumpToKeyframe('next'); return }
    if (e.key === '[' || e.code === 'BracketLeft') { e.preventDefault(); jumpToKeyframe('prev'); return }
    if (e.key === ']' || e.code === 'BracketRight') { e.preventDefault(); jumpToKeyframe('next'); return }

    // Arrow keys
    if (!dynCropBox || !canvas) return
    const baseStep = nudgeStep
    const step = e.shiftKey ? baseStep * 5 : baseStep

    // Ctrl+Arrow = RESIZE
    if (e.ctrlKey) {
      const resizeStep = e.shiftKey ? 10 : 2
      if (e.key === 'ArrowRight') { e.preventDefault(); setDynCropBox(prev => prev ? clampBox({ ...prev, w: prev.w + resizeStep, h: (prev.w + resizeStep) / dynAspect }, canvas.width, canvas.height, dynAspect) : prev); return }
      if (e.key === 'ArrowLeft') { e.preventDefault(); setDynCropBox(prev => prev ? clampBox({ ...prev, w: Math.max(MIN_BOX_DIM, prev.w - resizeStep), h: Math.max(MIN_BOX_DIM, prev.w - resizeStep) / dynAspect }, canvas.width, canvas.height, dynAspect) : prev); return }
      if (e.key === 'ArrowDown') { e.preventDefault(); setDynCropBox(prev => prev ? clampBox({ ...prev, h: prev.h + resizeStep, w: (prev.h + resizeStep) * dynAspect }, canvas.width, canvas.height, dynAspect) : prev); return }
      if (e.key === 'ArrowUp') { e.preventDefault(); setDynCropBox(prev => prev ? clampBox({ ...prev, h: Math.max(MIN_BOX_DIM, prev.h - resizeStep), w: Math.max(MIN_BOX_DIM, prev.h - resizeStep) * dynAspect }, canvas.width, canvas.height, dynAspect) : prev); return }
    }

    // Plain Arrow = MOVE
    if (e.key === 'ArrowLeft') { e.preventDefault(); setDynCropBox(prev => prev ? clampBox({ ...prev, x: prev.x - step }, canvas.width, canvas.height, dynAspect) : prev) }
    if (e.key === 'ArrowRight') { e.preventDefault(); setDynCropBox(prev => prev ? clampBox({ ...prev, x: prev.x + step }, canvas.width, canvas.height, dynAspect) : prev) }
    if (e.key === 'ArrowUp') { e.preventDefault(); setDynCropBox(prev => prev ? clampBox({ ...prev, y: prev.y - step }, canvas.width, canvas.height, dynAspect) : prev) }
    if (e.key === 'ArrowDown') { e.preventDefault(); setDynCropBox(prev => prev ? clampBox({ ...prev, y: prev.y + step }, canvas.width, canvas.height, dynAspect) : prev) }

    // +/= Grow, - Shrink
    if (e.key === '+' || e.key === '=') {
      e.preventDefault()
      setDynCropBox(prev => {
        if (!prev) return prev
        const cx = prev.x + prev.w / 2, cy = prev.y + prev.h / 2
        const nw = prev.w * 1.05, nh = nw / dynAspect
        return clampBox({ x: cx - nw / 2, y: cy - nh / 2, w: nw, h: nh }, canvas.width, canvas.height, dynAspect)
      })
      return
    }
    if (e.key === '-') {
      e.preventDefault()
      setDynCropBox(prev => {
        if (!prev) return prev
        const cx = prev.x + prev.w / 2, cy = prev.y + prev.h / 2
        const nw = Math.max(MIN_BOX_DIM, prev.w * 0.95), nh = nw / dynAspect
        return clampBox({ x: cx - nw / 2, y: cy - nh / 2, w: nw, h: nh }, canvas.width, canvas.height, dynAspect)
      })
      return
    }

    // F = Full, C = Center, R = Reset
    if (e.key === 'f' || e.key === 'F') {
      e.preventDefault()
      setDynCropBox(prev => {
        const h = canvas.height, w = h * dynAspect
        return clampBox({ x: (canvas.width - w) / 2, y: 0, w, h }, canvas.width, canvas.height, dynAspect)
      })
      showToast('📐 Full height', 'info')
      return
    }
    if (e.key === 'c' || e.key === 'C') {
      e.preventDefault()
      setDynCropBox(prev => prev ? { ...prev, x: (canvas.width - prev.w) / 2, y: (canvas.height - prev.h) / 2 } : prev)
      showToast('🎯 Centered', 'info')
      return
    }
    if (e.key === 'r' || e.key === 'R') {
      e.preventDefault()
      setDynCropBox(createDefaultBox(canvas.width, canvas.height, dynAspect))
      showToast('🔄 Reset to default', 'info')
      return
    }

    // 1/2/3 = Quick aspect (resize box to match — original dyn_aspect_zoom.js)
    if (e.key === '1') { e.preventDefault(); setDynAspect(9 / 16); if (canvas && dynCropBox) setDynCropBox(recalcBoxForAspect(dynCropBox, 9 / 16, canvas.width, canvas.height)); showToast('Dynamic aspect: 9:16', 'info'); return }
    if (e.key === '2') { e.preventDefault(); setDynAspect(4 / 5); if (canvas && dynCropBox) setDynCropBox(recalcBoxForAspect(dynCropBox, 4 / 5, canvas.width, canvas.height)); showToast('Dynamic aspect: 4:5', 'info'); return }
    if (e.key === '3') { e.preventDefault(); setDynAspect(1); if (canvas && dynCropBox) setDynCropBox(recalcBoxForAspect(dynCropBox, 1, canvas.width, canvas.height)); showToast('Dynamic aspect: 1:1', 'info'); return }
  }, [currentMode, videoRef, canvasRef, dynCropBox, setDynCropBox, dynCropBoxRef, dynAspect, setDynAspect,
    seekAmount, nudgeStep, startTime, setStartTime, endTime, setEndTime,
    dynKeyframes, setDynKeyframes, showToast, setIsPlaying, sceneCuts,
    addKeyframe, deleteNearestKeyframe, jumpToKeyframe, undo, redo, copyKeyframe, pasteKeyframe, pushUndo])

  useEffect(() => {
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [handleKeyDown])
}
