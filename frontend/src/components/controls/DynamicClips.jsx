import useAppStore from '../../store/useAppStore'

const DynamicClips = ({ ex }) => {
  const { dynClipCount, exportMode, setExportMode } = useAppStore()

  return (
    <div className="controls-bar">
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-key-line"></i> Dynamic Clips</span>
        <span className="clip-counter">{dynClipCount} clips</span>
        <button className="icon-btn btn-confirm" onClick={ex.confirmClip} title="Confirm"><i className="ri-check-line"></i></button>
        <button className="icon-btn" onClick={ex.resetForNext} title="Next"><i className="ri-skip-forward-line"></i></button>
        <button className="icon-btn" onClick={ex.clearAllClips} title="Clear all" style={{ color: '#ef4444', fontSize: 11 }}><i className="ri-delete-bin-line"></i></button>
        <div className="ctrl-div"></div>
        <div className="pill-group">
          <button className={`pill${exportMode === 'separate' ? ' active' : ''}`} onClick={() => setExportMode('separate')}>Separate</button>
          <button className={`pill${exportMode === 'merge' ? ' active' : ''}`} onClick={() => setExportMode('merge')}>Merge All</button>
        </div>
      </div>
    </div>
  )
}

export default DynamicClips
