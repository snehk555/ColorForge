import useAppStore from '../../store/useAppStore'

const ProgressBar = () => {
  const { progress } = useAppStore()
  
  if (!progress.active) return null

  return (
    <div className="progress-container active" id="progress-bar">
      <div className="progress-header"><span className="label">{progress.label}</span><span className="pct">{progress.pct}%</span></div>
      <div className="progress-track"><div className="progress-fill" style={{ width: `${progress.pct}%` }}></div></div>
    </div>
  )
}

export default ProgressBar
