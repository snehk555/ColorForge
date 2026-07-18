/**
 * ═══════════════════════════════════════════════════════
 * MaskPreviewOverlay — Renders mask as colored overlay on video
 * ═══════════════════════════════════════════════════════
 */
export default function MaskPreviewOverlay({ maskDataUrl, visible, opacity = 0.35 }) {
  if (!visible || !maskDataUrl) return null

  return (
    <div
      className="mask-preview-overlay"
      style={{
        position: 'absolute',
        top: 0,
        left: 0,
        width: '100%',
        height: '100%',
        pointerEvents: 'none',
        zIndex: 5,
        opacity: opacity,
        mixBlendMode: 'screen',
      }}
    >
      <img
        src={maskDataUrl}
        alt="Mask overlay"
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'contain',
          filter: 'sepia(1) saturate(5) hue-rotate(90deg)',  /* Green tint for FG */
        }}
      />
    </div>
  )
}
