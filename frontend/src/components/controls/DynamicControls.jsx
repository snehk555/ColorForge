import useAppStore from '../../store/useAppStore'

const DynamicControls = ({
  kf, sc,
  setAspect,
  smartStartTracking, smartCancelTracking, toggleAIPreview,
  applyAITimeRange,
  applySmoothPreset, applyJitterPreset
}) => {
  const {
    dynCropEnabled, setDynCropEnabled, dynAspect,
    dynPreviewZoom, setDynPreviewZoom,
    sceneCuts, sceneSens, setSceneSens, sceneKfDur, setSceneKfDur,
    dynKeyframes, expandedKFVisible, setExpandedKFVisible,
    trackDur, setTrackDur, modelName, setModelName,
    classFilter, setClassFilter,
    smoothPreset, smoothStrength, setSmoothStrength, smoothCamOn, setSmoothCamOn, smoothCameraFilter,
    jitterPreset, jitterOn, setJitterOn, jitterDeadzone, setJitterDeadzone, antiJitterFilter,
    aiTrackingJobId, aiPreviewActive,
    setAiPanelOpen, v5EasingType, setV5EasingType
  } = useAppStore()

  const aspectLabel = dynAspect === 1 ? '1:1' : dynAspect > 0.7 ? '4:5' : '9:16'

  return (
    <div className="controls-bar" id="dynamic-controls">
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-key-line"></i> Reframe</span>
        <label className="mini-switch" title="Enable dynamic crop">
          <input type="checkbox" checked={dynCropEnabled} onChange={() => setDynCropEnabled(!dynCropEnabled)} />
          <span className="mini-track"></span>
        </label>
        <div className="pill-group" id="dyn-aspect-pills">
          {['9:16', '4:5', '1:1'].map(a => <button key={a} className={`pill${aspectLabel === a ? ' active' : ''}`} onClick={() => setAspect(a)}>{a}</button>)}
        </div>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-zoom-in-line"></i> Zoom</span>
        <input type="range" className="zoom-slider" min="100" max="400" value={dynPreviewZoom * 100} onChange={e => setDynPreviewZoom(parseInt(e.target.value) / 100)} />
        <span className="zoom-val">{dynPreviewZoom.toFixed(1)}x</span>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-film-line"></i> Scene</span>
        <select className="ctrl-select" value={sceneSens} onChange={e => setSceneSens(e.target.value)}>
          <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option>
        </select>
        <button className="icon-btn" onClick={() => sc.scanScenes(sceneSens)} title="Scan scenes">🔍</button>
        <span className="clip-counter" style={{ fontSize: 9 }}>{sceneCuts.length} cuts</span>
        <select className="ctrl-select" value={sceneKfDur} onChange={e => setSceneKfDur(parseInt(e.target.value))} style={{ width: 55, fontSize: 9 }}>
          <option value="5">5s</option><option value="10">10s</option><option value="15">15s</option><option value="30">30s</option><option value="60">60s</option><option value="0">Full</option>
        </select>
        <button className="icon-btn btn-confirm" onClick={() => sc.sceneCutsToKeyframes(sceneKfDur)} style={{ fontSize: 9, padding: '2px 5px' }}>Scene→KF</button>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-diamond-line"></i> Keyframes</span>
        <span className="clip-counter">{dynKeyframes.length} KF</span>
        <button className="icon-btn" onClick={() => setExpandedKFVisible(!expandedKFVisible)} style={{ padding: '2px 5px', fontSize: 10 }}>
          {expandedKFVisible ? 'KF▴' : 'KF▾'}
        </button>
        <button className="icon-btn btn-confirm" onClick={kf.addKeyframe} title="Add keyframe (S)"><i className="ri-add-line"></i></button>
        <button className="icon-btn" onClick={kf.deleteNearestKeyframe} title="Delete nearest (D)"><i className="ri-delete-bin-line"></i></button>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <span className="ctrl-label" title="How long the AI should track"><i className="ri-robot-line"></i> AI</span>
        <select className="ctrl-select" value={trackDur} onChange={e => setTrackDur(parseInt(e.target.value))}>
          <option value="5">5s</option><option value="10">10s</option><option value="15">15s</option><option value="30">30s</option><option value="60">60s</option><option value="0">Full Range</option>
        </select>
        <button className="icon-btn" onClick={applyAITimeRange} style={{ padding: '2px 6px', fontSize: 11 }}>↓T</button>
        <select className="ctrl-select" value={modelName} onChange={e => setModelName(e.target.value)}>
          <option value="nano-seg">⚡ Fast</option><option value="small-seg">Balanced</option><option value="medium-seg">Accurate</option><option value="large-seg">🏆 Best</option>
        </select>
        <button className="icon-btn" onClick={() => setAiPanelOpen(v => !v)} style={{ fontSize: 10 }}>⚙</button>
        <button className="icon-btn btn-confirm" onClick={smartStartTracking} id="ai-track-btn" disabled={!!aiTrackingJobId}>{aiTrackingJobId ? <><i className="ri-loader-4-line spin"></i> Tracking...</> : <><i className="ri-focus-3-line"></i> Track</>}</button>
        <button className="icon-btn" onClick={smartCancelTracking}><i className="ri-stop-circle-line"></i></button>
        <button className={`icon-btn${aiPreviewActive ? ' btn-confirm' : ''}`} id="ai-preview-btn" onClick={toggleAIPreview}>{aiPreviewActive ? <><i className="ri-stop-circle-line"></i> Stop</> : <><i className="ri-play-circle-line"></i> Preview</>}</button>
      </div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-focus-3-line"></i> Focus</span>
        <select className="ctrl-select" value={classFilter} onChange={e => setClassFilter(e.target.value)}>
          <option value="0">👤 Person</option><option value="1">🚲 Bicycle</option><option value="2">🚗 Car</option><option value="3">🏍️ Motorcycle</option><option value="5">🚌 Bus</option><option value="7">🚛 Truck</option><option value="15">🐈 Cat</option><option value="16">🐕 Dog</option><option value="17">🐴 Horse</option><option value="32">⚽ Sports Ball</option><option value="all">🌐 All</option>
        </select>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-movie-2-line"></i> Smooth</span>
        <select className="ctrl-select" value={smoothPreset} onChange={e => applySmoothPreset(e.target.value)}>
          <option value="off">OFF</option><option value="interview">🎙️ Interview</option><option value="default">📹 Default</option><option value="cinematic">🎬 Cinematic</option><option value="fast">⚡ Fast</option><option value="vlog">📱 Vlog</option><option value="manual">🔧 Manual</option>
        </select>
        <label className="reid-toggle">
          <input type="checkbox" checked={smoothCamOn} onChange={e => { setSmoothCamOn(e.target.checked); smoothCameraFilter.enabled = e.target.checked }} />
          <span className="reid-label">🎬 Cam</span>
        </label>
        <input type="range" className="zoom-slider" style={{ width: 50 }} min="0.3" max="0.97" step="0.02" value={smoothStrength} onChange={e => { const v = parseFloat(e.target.value); setSmoothStrength(v); smoothCameraFilter.strength = v }} />
        <span className="clip-counter" style={{ minWidth: 24 }}>{smoothStrength.toFixed(2)}</span>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <select className="ctrl-select" value={jitterPreset} onChange={e => applyJitterPreset(e.target.value)}>
          <option value="off">OFF</option><option value="light">🟢 Light (2px)</option><option value="medium">🟡 Medium (4px)</option><option value="strong">🟠 Strong (7px)</option><option value="max">🔴 Max (10px)</option><option value="manual">🔧 Manual</option>
        </select>
        <label className="reid-toggle">
          <input type="checkbox" checked={jitterOn} onChange={e => { setJitterOn(e.target.checked); antiJitterFilter.enabled = e.target.checked }} />
          <span className="reid-label">📐 Jitter</span>
        </label>
        <input type="range" className="zoom-slider" style={{ width: 35 }} min="1" max="10" step="1" value={jitterDeadzone} onChange={e => { const v = parseInt(e.target.value); setJitterDeadzone(v); antiJitterFilter.deadZone = v }} disabled={!jitterOn} />
        <span className="clip-counter" style={{ minWidth: 24 }}>{jitterDeadzone}px</span>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-line-chart-line"></i> Ease</span>
        <select className="ctrl-select" value={v5EasingType} onChange={e => setV5EasingType(e.target.value)} style={{ maxWidth: 120, fontSize: 10 }}>
          <optgroup label="─ Standard ─"><option value="linear">Linear</option></optgroup>
          <optgroup label="─ Quadratic ─"><option value="ease_in_quad">Quad In</option><option value="ease_out_quad">Quad Out</option><option value="ease_in_out_quad">Quad InOut</option></optgroup>
          <optgroup label="─ Cubic ─"><option value="ease_in_cubic">Cubic In</option><option value="ease_out_cubic">Cubic Out ★</option><option value="ease_in_out_cubic">Cubic InOut</option></optgroup>
          <optgroup label="─ Quartic ─"><option value="ease_in_quart">Quart In</option><option value="ease_out_quart">Quart Out</option><option value="ease_in_out_quart">Quart InOut</option></optgroup>
          <optgroup label="─ Quintic ─"><option value="ease_in_quint">Quint In</option><option value="ease_out_quint">Quint Out</option><option value="ease_in_out_quint">Quint InOut</option></optgroup>
          <optgroup label="─ Sine ─"><option value="ease_in_sine">Sine In</option><option value="ease_out_sine">Sine Out</option><option value="ease_in_out_sine">Sine InOut</option></optgroup>
          <optgroup label="─ Exponential ─"><option value="ease_in_expo">Expo In</option><option value="ease_out_expo">Expo Out</option><option value="ease_in_out_expo">Expo InOut</option></optgroup>
          <optgroup label="─ Circular ─"><option value="ease_in_circ">Circ In</option><option value="ease_out_circ">Circ Out</option><option value="ease_in_out_circ">Circ InOut</option></optgroup>
          <optgroup label="─ Elastic ─"><option value="ease_in_elastic">Elastic In</option><option value="ease_out_elastic">Elastic Out</option><option value="ease_in_out_elastic">Elastic InOut</option></optgroup>
          <optgroup label="─ Back ─"><option value="ease_in_back">Back In</option><option value="ease_out_back">Back Out</option><option value="ease_in_out_back">Back InOut</option></optgroup>
          <optgroup label="─ Bounce ─"><option value="ease_in_bounce">Bounce In</option><option value="ease_out_bounce">Bounce Out</option><option value="ease_in_out_bounce">Bounce InOut</option></optgroup>
        </select>
      </div>
    </div>
  )
}

export default DynamicControls
