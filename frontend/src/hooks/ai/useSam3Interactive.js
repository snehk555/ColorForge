/**
 * ═══════════════════════════════════════════════════════
 * useSam3Interactive — Hook for SAM3 point accumulation
 * ═══════════════════════════════════════════════════════
 */
import { useState, useCallback } from 'react'

export default function useSam3Interactive() {
  const [sam3Points, setSam3Points] = useState([])

  /**
   * Add a point [x, y, label] where label=1 for FG, 0 for BG.
   * x, y are in video frame pixel coordinates.
   */
  const addPoint = useCallback((x, y, label = 1) => {
    setSam3Points(prev => [...prev, [Math.round(x), Math.round(y), label]])
  }, [])

  const clearPoints = useCallback(() => {
    setSam3Points([])
  }, [])

  return {
    sam3Points,
    addPoint,
    clearPoints,
  }
}
