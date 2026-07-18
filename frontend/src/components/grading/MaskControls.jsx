/**
 * ═══════════════════════════════════════════════════════
 * MaskControls — Mask UI with model dropdowns, class filter, text prompt
 * ═══════════════════════════════════════════════════════
 */
const YOLO_MODELS = [
  { value: 'nano-seg', label: '⚡ Nano (~60MB)' },
  { value: 'small-seg', label: '🔹 Small (~100MB)' },
  { value: 'medium-seg', label: '🔷 Medium (~200MB)' },
  { value: 'large-seg', label: '🏆 Large (~400MB)' },
  { value: 'xlarge-seg', label: '💎 XLarge (~700MB)' },
]

const COCO_CLASSES = [
  { value: '', label: 'All Objects' },
  { value: '0', label: 'Person' },
  { value: '2', label: 'Car' },
  { value: '7', label: 'Truck' },
  { value: '5', label: 'Bus' },
  { value: '1', label: 'Bicycle' },
  { value: '3', label: 'Motorcycle' },
  { value: '15', label: 'Cat' },
  { value: '16', label: 'Dog' },
  { value: '14', label: 'Bird' },
  { value: '24', label: 'Backpack' },
  { value: '56', label: 'Chair' },
  { value: '60', label: 'Bed' },
  { value: '62', label: 'TV' },
  { value: '63', label: 'Laptop' },
  { value: '67', label: 'Phone' },
]

export default function MaskControls({
  maskMode, setMaskMode,
  yoloModel, setYoloModel,
  classFilter, setClassFilter,
  sam3TextPrompt, setSam3TextPrompt,
  onGenerateMask, maskLoading, hasMask, onClearMask,
  sam3Points, onClearSam3Points,
}) {
  return (
    <div className="mask-controls">
      <div className="mask-controls-header">
        <span className="grading-sliders-title">🎭 Mask</span>
      </div>

      {/* Mode Selector */}
      <div className="mask-mode-row">
        <span className="grading-slider-label">Mode</span>
        <div className="pill-group">
          {['yolo', 'sam3', 'hybrid'].map(m => (
            <button
              key={m}
              className={`pill${maskMode === m ? ' active' : ''}`}
              onClick={() => setMaskMode(m)}
            >
              {m === 'yolo' && '⚡ YOLO26'}
              {m === 'sam3' && '🎯 SAM3'}
              {m === 'hybrid' && '🔀 YOLO+SAM3'}
            </button>
          ))}
        </div>
      </div>

      {/* YOLO Model Dropdown */}
      {(maskMode === 'yolo' || maskMode === 'hybrid') && (
        <div className="mask-mode-row">
          <span className="grading-slider-label">YOLO26 Model</span>
          <select className="ctrl-select" value={yoloModel || 'nano-seg'} onChange={e => setYoloModel(e.target.value)}>
            {YOLO_MODELS.map(m => <option key={m.value} value={m.value}>{m.label}</option>)}
          </select>
        </div>
      )}

      {/* Class Filter */}
      {(maskMode === 'yolo' || maskMode === 'hybrid') && (
        <div className="mask-mode-row">
          <span className="grading-slider-label">Class Filter</span>
          <select className="ctrl-select" value={classFilter || ''} onChange={e => setClassFilter(e.target.value)}>
            {COCO_CLASSES.map(c => <option key={c.value} value={c.value}>{c.label}</option>)}
          </select>
        </div>
      )}

      {/* SAM3 Interactive Info */}
      {(maskMode === 'sam3' || maskMode === 'hybrid') && (
        <div className="mask-sam3-info">
          <p style={{ fontSize: 9, color: 'var(--text2)', margin: '2px 0' }}>
            <strong>SAM3</strong> ({'\u2248'}3.4GB, PCS) — auto-downloads on first use
          </p>
          <p style={{ fontSize: 9, color: 'var(--dim)', margin: '2px 0' }}>
            🖱️ <strong>Left-click</strong> video = FG point (green) &nbsp;|&nbsp;
            🖱️ <strong>Right-click</strong> = BG point (red)<br />
            Points: <strong>{sam3Points?.length || 0}</strong>
          </p>
          {sam3Points?.length > 0 && (
            <button className="icon-btn btn-mini" onClick={onClearSam3Points} style={{ fontSize: 8, marginTop: 2 }}>✕ Clear Points</button>
          )}
        </div>
      )}

      {/* SAM3 Text Prompt */}
      {maskMode === 'sam3' && (
        <div className="mask-mode-row">
          <span className="grading-slider-label">Text Prompt</span>
          <input
            type="text"
            className="ctrl-input"
            placeholder="e.g. person, car, sky..."
            value={sam3TextPrompt || ''}
            onChange={e => setSam3TextPrompt(e.target.value)}
            style={{ flex: 1, fontSize: 10 }}
          />
        </div>
      )}

      {/* Actions */}
      <div className="mask-actions">
        <button
          className="icon-btn btn-confirm"
          onClick={onGenerateMask}
          disabled={maskLoading}
          style={{ fontSize: 10, flex: 1 }}
        >
          {maskLoading ? (
            <><i className="ri-loader-4-line spin"></i> Generating...</>
          ) : (
            <><i className="ri-focus-3-line"></i> Generate Mask</>
          )}
        </button>
        {hasMask && (
          <button className="icon-btn" onClick={onClearMask} title="Clear Mask" style={{ fontSize: 10 }}>
            🗑️
          </button>
        )}
      </div>

      {hasMask && (
        <div style={{ fontSize: 9, color: '#00ff88', padding: '2px 0' }}>
          ✅ Mask active — FG/BG grading will use this mask
        </div>
      )}
    </div>
  )
}
