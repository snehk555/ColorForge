import useAppStore from '../../store/useAppStore'

const SharedControls = ({ jumpToStart, jumpToEnd, setSpeed }) => {
  const {
    startTime, setStartTime,
    endTime, setEndTime,
    seekAmount, setSeekAmount,
    nudgeStep, setNudgeStep,
    playbackRate
  } = useAppStore()

  return (
    <div className="controls-bar" id="shared-controls">
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-timer-line"></i> Clip</span>
        <div className="time-inputs">
          <div className="time-wrap">
            <input type="number" className="ctrl-input time-in" value={startTime} onChange={e => setStartTime(e.target.value)} step="0.01" placeholder="Start" />
            <span className="badge badge-j">J</span>
            <button className="icon-btn btn-mini" onClick={jumpToStart} title="Jump to Start">|◀</button>
          </div>
          <span className="time-sep">→</span>
          <div className="time-wrap">
            <input type="number" className="ctrl-input time-in" value={endTime} onChange={e => setEndTime(e.target.value)} step="0.01" placeholder="End" />
            <span className="badge badge-k">K</span>
            <button className="icon-btn btn-mini" onClick={jumpToEnd} title="Jump to End">▶|</button>
          </div>
        </div>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-skip-forward-line"></i> Seek</span>
        <select className="ctrl-select" value={seekAmount} onChange={e => setSeekAmount(parseInt(e.target.value))}>
          <option value="1">1s</option><option value="2">2s</option><option value="5">5s</option><option value="10">10s</option><option value="30">30s</option>
        </select>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-drag-move-line"></i> Nudge</span>
        <select className="ctrl-select" value={nudgeStep} onChange={e => setNudgeStep(parseInt(e.target.value))}>
          <option value="1">1px</option><option value="2">2px</option><option value="5">5px</option><option value="10">10px</option><option value="20">20px</option><option value="50">50px</option>
        </select>
      </div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-speed-line"></i> Speed</span>
        <select className="ctrl-select" value={playbackRate} onChange={e => setSpeed(e.target.value)}>
          <option value="0.25">0.25x</option><option value="0.5">0.5x</option><option value="0.75">0.75x</option><option value="1">1x</option><option value="1.25">1.25x</option><option value="1.5">1.5x</option><option value="2">2x</option>
        </select>
      </div>
    </div>
  )
}

export default SharedControls
