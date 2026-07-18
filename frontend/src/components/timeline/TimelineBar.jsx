import { formatTimePrecise } from '../../utils/state/dynUtils'
import useAppStore from '../../store/useAppStore'

const TimelineBar = ({ seekTo, togglePlay }) => {
  const {
    isPlaying, currentTime, duration,
    dynKeyframes, sceneCuts, outputBlocks,
    videoRef, setDynCropBox, setActiveOutputBlockId
  } = useAppStore()

  const visibleOutputBlocks = outputBlocks.filter((block) => !block.deleted)

  return (
    <div className="timeline-bar">
      <button className="icon-btn play-btn" onClick={togglePlay}><i className={isPlaying ? 'ri-pause-fill' : 'ri-play-fill'}></i></button>
      <span className="time-display">{formatTimePrecise(currentTime, 3)}</span>
      <div className="timeline-wrapper">
        <input type="range" className="timeline-slider" min="0" max="100" step="0.1" value={duration ? (currentTime / duration) * 100 : 0} onChange={e => seekTo(e.target.value)} />
        <div className="dyn-keyframe-track" id="dyn-keyframe-track">
          {dynKeyframes.map((k, i) => {
            const pct = duration ? (k.time / duration) * 100 : 0
            const isAi = k.source === 'ai' || k.source === 'flow'
            const relatedBlock = visibleOutputBlocks.find((block) => block.source_keyframe_id === k.source_id && Number(block.copy_index || 0) === 0)
              || visibleOutputBlocks.find((block) => block.source_keyframe_id === k.source_id)
            if (!relatedBlock) return null
            return <div key={k.source_id || i} className={`kf-diamond${isAi ? ' kf-ai' : ''}`} style={{ left: `${pct}%` }} onClick={() => {
              if (videoRef.current) videoRef.current.currentTime = k.time
              setDynCropBox({ ...k.box })
              if (relatedBlock) setActiveOutputBlockId(relatedBlock.instance_id)
            }} title={`KF #${k.label_number || i + 1} @${formatTimePrecise(k.time)}`}></div>
          })}
          {sceneCuts.map((t, i) => {
            const pct = duration ? (t / duration) * 100 : 0
            return <div key={`sc-${i}`} className="scene-marker" style={{ left: `${pct}%` }}></div>
          })}
        </div>
      </div>
      <span className="time-display">{formatTimePrecise(duration, 3)}</span>
    </div>
  )
}

export default TimelineBar
