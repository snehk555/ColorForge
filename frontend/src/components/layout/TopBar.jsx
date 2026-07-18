import ColorGradingToggle from '../grading/ColorGradingToggle'
import useAppStore from '../../store/useAppStore'

const TopBar = ({ pickFile, loadVideo, cg, handleExport }) => {
  const {
    videoPath, setVideoPath,
    gpuBadgeText,
    setShortcutsOpen,
    gpuPanelOpen, setGpuPanelOpen
  } = useAppStore()

  return (
    <div className="top-bar">
      <div className="top-left">
        <span className="brand"><i className="ri-key-line"></i> Dynamic Reframe</span>
        <div className="mode-badge"><i className="ri-key-line"></i> Dynamic Mode</div>
        <div className="file-picker">
          <input type="text" className="ctrl-input file-input" value={videoPath} onChange={e => setVideoPath(e.target.value)} placeholder="Select video or paste path..." />
          <button className="icon-btn" onClick={pickFile} title="Browse"><i className="ri-folder-open-line"></i></button>
          <button className="icon-btn btn-go" onClick={loadVideo} title="Load"><i className="ri-play-circle-line"></i></button>
        </div>
      </div>
      <div className="top-right">
        <span className="gpu-status" title="Render mode">{gpuBadgeText}</span>
        <button className="icon-btn" onClick={() => setShortcutsOpen(v => !v)} title="Keyboard Shortcuts (?)" style={{ fontSize: 13 }}>⌨</button>
        <ColorGradingToggle gradingOpen={cg.gradingPanelOpen} onToggle={cg.toggleGrading} />
        <button className="icon-btn" onClick={() => setGpuPanelOpen(v => !v)} title="Quality Settings" style={{ fontSize: 10, padding: '3px 8px', color: gpuPanelOpen ? '#38bdf8' : '' }}><i className="ri-settings-3-line"></i> Quality {gpuPanelOpen && '⚙️'}</button>
        <button className="btn-export" onClick={handleExport} id="export-btn">
          <span className="btn-export-bg"></span>
          <span className="btn-export-content"><span className="btn-text"><i className="ri-scissors-cut-line"></i> Export</span></span>
        </button>
      </div>
    </div>
  )
}

export default TopBar
