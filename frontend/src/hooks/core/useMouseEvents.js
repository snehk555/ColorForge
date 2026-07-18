// ═══════════════════════════════════════════════════════════
// useMouseEvents.js — Mouse Drag/Resize on Canvas
// Ported from DynamicMode dyn_mouse_events.js
// ═══════════════════════════════════════════════════════════
import { useEffect, useRef, useCallback } from 'react'
import { hitHandle, hitBox } from '../../utils/canvas/hitDetection'
import { clampBox, MIN_BOX_DIM } from '../../utils/video/cropBox'
import useAppStore from '../../store/useAppStore'

export default function useMouseEvents() {
  const {
    canvasRef, dynCropBox, dynCropBoxRef, setDynCropBox, dynCropEnabled, dynAspect,
    currentMode, dynKeyframes, setDynKeyframes, expandedKFActiveIdx, videoRef
  } = useAppStore()

  const dragState = useRef({
    dragging: false, resizing: false,
    startX: 0, startY: 0, dragOX: 0, dragOY: 0
  })

  const handleMouseDown = useCallback((e) => {
    const canvas = canvasRef.current
    if (currentMode !== 'dynamic' || !dynCropEnabled || !canvas) return
    const r = canvas.getBoundingClientRect()
    const mx = e.clientX - r.left, my = e.clientY - r.top
    const currentBox = dynCropBoxRef.current || dynCropBox
    if (!currentBox) return

    const handle = hitHandle(mx, my, currentBox)
    if (handle) {
      dragState.current.resizing = true
      const b = currentBox
      if (handle === 'tl') { dragState.current.startX = b.x + b.w; dragState.current.startY = b.y + b.h }
      if (handle === 'tr') { dragState.current.startX = b.x; dragState.current.startY = b.y + b.h }
      if (handle === 'bl') { dragState.current.startX = b.x + b.w; dragState.current.startY = b.y }
      if (handle === 'br') { dragState.current.startX = b.x; dragState.current.startY = b.y }
      return
    }

    if (hitBox(mx, my, currentBox)) {
      dragState.current.dragging = true
      dragState.current.dragOX = mx - currentBox.x
      dragState.current.dragOY = my - currentBox.y
      canvas.style.cursor = 'grabbing'
    }
  }, [canvasRef, dynCropBox, dynCropBoxRef, dynCropEnabled, currentMode])

  const handleMouseMove = useCallback((e) => {
    const canvas = canvasRef.current
    if (currentMode !== 'dynamic' || !dynCropEnabled || !canvas) return
    const r = canvas.getBoundingClientRect()
    const mx = e.clientX - r.left, my = e.clientY - r.top
    const ds = dragState.current
    const currentBox = dynCropBoxRef.current || dynCropBox

    if (ds.resizing) {
      let dx = mx - ds.startX, dy = my - ds.startY
      if (Math.abs(dy) > Math.abs(dx) * (1 / dynAspect)) dx = Math.sign(dx || 1) * Math.abs(dy) * dynAspect
      else dy = Math.sign(dy || 1) * Math.abs(dx) / dynAspect
      if (Math.abs(dx) < MIN_BOX_DIM) { dx = Math.sign(dx || 1) * MIN_BOX_DIM; dy = Math.sign(dy || 1) * MIN_BOX_DIM / dynAspect }
      const newBox = { x: dx < 0 ? ds.startX + dx : ds.startX, y: dy < 0 ? ds.startY + dy : ds.startY, w: Math.abs(dx), h: Math.abs(dy) }
      setDynCropBox(clampBox(newBox, canvas.width, canvas.height, dynAspect))
      return
    }

    if (ds.dragging && currentBox) {
      const newBox = { ...currentBox, x: mx - ds.dragOX, y: my - ds.dragOY }
      setDynCropBox(clampBox(newBox, canvas.width, canvas.height, dynAspect))
      return
    }

    if (!currentBox) { canvas.style.cursor = 'default'; return }

    // Cursor update
    const h = hitHandle(mx, my, currentBox)
    if (h) canvas.style.cursor = (h === 'tl' || h === 'br') ? 'nwse-resize' : 'nesw-resize'
    else if (hitBox(mx, my, currentBox)) canvas.style.cursor = 'grab'
    else canvas.style.cursor = 'default'
  }, [canvasRef, dynCropBox, dynCropBoxRef, setDynCropBox, dynCropEnabled, dynAspect, currentMode])

  const handleMouseUp = useCallback(() => {
    if (currentMode !== 'dynamic') return
    const ds = dragState.current
    const wasDragging = ds.dragging, wasResizing = ds.resizing
    ds.dragging = false; ds.resizing = false
    const canvas = canvasRef.current
    const currentBox = dynCropBoxRef.current || dynCropBox
    if (canvas) canvas.style.cursor = 'default'

    // Auto-save box back to active keyframe
    if ((wasDragging || wasResizing) && currentBox && expandedKFActiveIdx >= 0 && expandedKFActiveIdx < dynKeyframes.length) {
      const kf = dynKeyframes[expandedKFActiveIdx]
      const video = videoRef.current
      if (video && Math.abs(video.currentTime - kf.time) < 0.5) {
        const roundedBox = {
          x: Math.round(currentBox.x),
          y: Math.round(currentBox.y),
          w: Math.round(currentBox.w),
          h: Math.round(currentBox.h),
        }
        setDynKeyframes(prev => prev.map((item, idx) => (
          idx === expandedKFActiveIdx ? { ...item, box: roundedBox, source: 'manual' } : item
        )))
      }
    }
  }, [currentMode, canvasRef, dynCropBox, dynCropBoxRef, dynKeyframes, expandedKFActiveIdx, videoRef, setDynKeyframes])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    canvas.addEventListener('mousedown', handleMouseDown)
    canvas.addEventListener('mousemove', handleMouseMove)
    canvas.addEventListener('mouseup', handleMouseUp)
    canvas.addEventListener('mouseleave', handleMouseUp)
    window.addEventListener('mouseup', handleMouseUp)
    return () => {
      canvas.removeEventListener('mousedown', handleMouseDown)
      canvas.removeEventListener('mousemove', handleMouseMove)
      canvas.removeEventListener('mouseup', handleMouseUp)
      canvas.removeEventListener('mouseleave', handleMouseUp)
      window.removeEventListener('mouseup', handleMouseUp)
    }
  }, [canvasRef, handleMouseDown, handleMouseMove, handleMouseUp])
}
