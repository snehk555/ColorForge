import useAppStore from '../../store/useAppStore'

const AITrackerPanel = ({ isOpen, ct, applyTrackerPresetFn }) => {
  const {
    trackerPreset, 
    detectInterval, setDetectInterval,
    kfInterval, setKfInterval,
    personConf, setPersonConf,
    edgeCorrection, setEdgeCorrection,
    sceneThreshold, setSceneThreshold
  } = useAppStore()

  if (!isOpen) return null

  return (
    <div className="controls-bar" style={{ background: 'linear-gradient(135deg,#0a1628,#0d1117)', border: '1px solid rgba(0,229,255,0.2)', flexWrap: 'wrap' }}>
      <div className="ctrl-group">
        <span className="ctrl-label" style={{ color: '#38bdf8' }}><i className="ri-magic-line"></i> Preset</span>
        <select className="ctrl-select" value={trackerPreset} onChange={e => applyTrackerPresetFn(e.target.value)} style={{ minWidth: 100 }}>
          <option value="" disabled>🎯 Choose...</option><option value="off">⬛ OFF (Manual)</option><option value="beginner">🟢 Beginner</option><option value="balanced">🟡 Balanced</option><option value="professional">🔴 Pro</option><option value="interview">🎙️ Interview</option><option value="sports">⚡ Sports</option>
        </select>
      </div>
      <div className="ctrl-group" style={{ width: '100%', marginTop: 5, background: 'rgba(0,0,0,0.2)', padding: 6, borderRadius: 4 }}>
        <label className="reid-toggle"><input type="checkbox" checked={ct.useRemoteGpu} onChange={e => ct.setUseRemoteGpu(e.target.checked)} /><span className="reid-label" style={{ color: '#a855f7' }}>☁️ Cloud GPU</span></label>
        <input type="text" value={ct.remoteGpuUrl} onChange={e => ct.setRemoteGpuUrl(e.target.value)} placeholder="Paste Cloudflare URL here..." style={{ flexGrow: 1, minWidth: 150, marginLeft: 8, padding: 4, border: '1px solid #333', borderRadius: 4, background: '#111', color: '#fff', fontSize: 11 }} />
      </div>
      {ct.useRemoteGpu && <div style={{ width: '100%', marginTop: 4, background: 'rgba(34,197,94,0.08)', padding: 6, borderRadius: 4 }}>
        <span style={{ fontSize: 9, color: '#22c55e', fontWeight: 600, marginBottom: 3, display: 'block' }}>📂 Google Drive Video Path</span>
        <div style={{ marginTop: 4 }}>
          <input type="text" value={ct.driveVideoPath} onChange={e => ct.setDriveVideoPath(e.target.value)} placeholder="video.mp4 or /content/drive/... path" style={{ width: '100%', padding: 4, border: '1px solid #22c55e', borderRadius: 4, background: '#0a1f0a', color: '#22c55e', fontSize: 10 }} />
          <button onClick={ct.listDriveVideos} style={{ marginTop: 3, fontSize: 9, padding: '2px 8px', background: '#22c55e33', color: '#22c55e', border: '1px solid #22c55e44', borderRadius: 3, cursor: 'pointer' }}>📂 List Drive Videos</button>
          {ct.isFetchingDriveList ? (
            <div style={{ fontSize: 9, color: '#666', marginTop: 2 }}>⏳ Loading...</div>
          ) : ct.driveVideoList && ct.driveVideoList.length > 0 ? (
            <div style={{ fontSize: 9, color: '#666', marginTop: 2, maxHeight: 100, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 2 }}>
              {ct.driveVideoList.map(v => (
                <div key={v.path} onClick={() => ct.setDriveVideoPath(v.path)} style={{ cursor: 'pointer', padding: '2px 4px', background: 'rgba(255,255,255,0.05)', borderRadius: 3 }}>
                  📄 {v.name} <span style={{ color: '#888' }}>({v.size_mb}MB)</span>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      </div>}
      <div className="ctrl-div" style={{ width: '100%', margin: '8px 0' }}></div>
      <div className="ctrl-group">
        <span className="ctrl-label" style={{ color: '#38bdf8' }}><i className="ri-cpu-line"></i> AI</span>
        <label style={{ fontSize: 9, color: 'var(--dim)' }}>Detect every</label>
        <select className="ctrl-select" value={detectInterval} onChange={e => setDetectInterval(parseInt(e.target.value))}>
          <option value="2">2 frames</option><option value="3">3 frames</option><option value="5">5 frames</option><option value="8">8 frames</option><option value="10">10 frames</option>
        </select>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-bookmark-line"></i> KF</span>
        <select className="ctrl-select" value={kfInterval} onChange={e => setKfInterval(parseFloat(e.target.value))}>
          <option value="0.25">0.25s</option><option value="0.5">0.5s</option><option value="0.75">0.75s</option><option value="1.0">1.0s</option><option value="1.5">1.5s</option><option value="2.0">2.0s</option><option value="3.0">3.0s</option><option value="5.0">5.0s</option>
        </select>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-bar-chart-line"></i> Conf</span>
        <select className="ctrl-select" value={personConf} onChange={e => setPersonConf(parseFloat(e.target.value))}>
          <option value="0.10">10%</option><option value="0.15">15%</option><option value="0.20">20%</option><option value="0.25">25%</option><option value="0.30">30%</option><option value="0.35">35% (Default)</option><option value="0.45">45%</option><option value="0.55">55%</option><option value="0.70">70%</option><option value="0.85">85%</option><option value="0.95">95%</option>
        </select>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <label className="reid-toggle"><input type="checkbox" checked={edgeCorrection} onChange={e => setEdgeCorrection(e.target.checked)} /><span className="reid-label">✂ Edge Fix</span></label>
      </div>
      <div className="ctrl-div"></div>
      <div className="ctrl-group">
        <span className="ctrl-label"><i className="ri-movie-line"></i> Scene</span>
        <select className="ctrl-select" value={sceneThreshold} onChange={e => setSceneThreshold(parseInt(e.target.value))}>
          <option value="30">30 (Sensitive)</option><option value="50">50 (Default)</option><option value="75">75 (Lenient)</option>
        </select>
      </div>
    </div>
  )
}

export default AITrackerPanel
