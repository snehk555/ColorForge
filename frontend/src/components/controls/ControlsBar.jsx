export default function ControlsBar({
  startTime, setStartTime, endTime, setEndTime, jumpToTime,
  seekAmount, setSeekAmount, nudgeStep, setNudgeStep,
  playbackSpeed, setSpeed
}) {
  return (
    <div className="controls-bar">
      {/* Clip (J/K) */}
      <div className="ctrl-group">
        <span className="ctrl-label">⏱ Clip</span>
        <div className="time-inputs">
          <div className="time-wrap">
            <input
              type="number"
              className="ctrl-input time-in"
              value={startTime}
              onChange={(e) => setStartTime(e.target.value)}
              step="0.1" placeholder="Start"
            />
            <span className="badge badge-j">J</span>
          </div>
          <span className="time-sep">→</span>
          <div className="time-wrap">
            <input
              type="number"
              className="ctrl-input time-in"
              value={endTime}
              onChange={(e) => setEndTime(e.target.value)}
              step="0.1" placeholder="End"
            />
            <span className="badge badge-k">K</span>
          </div>
        </div>
      </div>

      <div className="ctrl-div"></div>

      {/* Seek */}
      <div className="ctrl-group">
        <span className="ctrl-label">⏭ Seek</span>
        <select className="ctrl-select" value={seekAmount} onChange={(e) => setSeekAmount(Number(e.target.value))}>
          <option value={1}>1s</option>
          <option value={2}>2s</option>
          <option value={5}>5s</option>
          <option value={10}>10s</option>
          <option value={30}>30s</option>
        </select>
      </div>

      <div className="ctrl-div"></div>

      {/* Nudge */}
      <div className="ctrl-group">
        <span className="ctrl-label">↔ Nudge</span>
        <select className="ctrl-select" value={nudgeStep} onChange={(e) => setNudgeStep(Number(e.target.value))}>
          <option value={1}>1px</option>
          <option value={2}>2px</option>
          <option value={5}>5px</option>
          <option value={10}>10px</option>
          <option value={20}>20px</option>
          <option value={50}>50px</option>
        </select>
      </div>

      {/* Speed */}
      <div className="ctrl-group">
        <span className="ctrl-label">⏩ Speed</span>
        <select className="ctrl-select" value={playbackSpeed} onChange={(e) => setSpeed(e.target.value)}>
          <option value="0.25">0.25x</option>
          <option value="0.5">0.5x</option>
          <option value="0.75">0.75x</option>
          <option value="1">1x</option>
          <option value="1.25">1.25x</option>
          <option value="1.5">1.5x</option>
          <option value="2">2x</option>
        </select>
      </div>
    </div>
  )
}
