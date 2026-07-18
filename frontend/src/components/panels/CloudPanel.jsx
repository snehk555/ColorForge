// ═══════════════════════════════════════════════════════════
// CloudPanel.jsx — Cloud GPU Tracking Panel
// Only Google Drive mode — the most reliable cloud method
// ═══════════════════════════════════════════════════════════
import React, { useEffect } from 'react'

export default function CloudPanel({ cloudTracking }) {
  const {
    useRemoteGpu, setUseRemoteGpu, remoteGpuUrl, setRemoteGpuUrl,
    cloudMode, setCloudMode, driveVideoPath, setDriveVideoPath,
    driveVideoList, listDriveVideos
  } = cloudTracking

  // Always force Drive mode when Cloud GPU is enabled
  useEffect(() => {
    if (useRemoteGpu && cloudMode !== 'drive') {
      setCloudMode('drive')
    }
  }, [useRemoteGpu])

  return (
    <div className="cloud-panel-section">
      <div className="control-row">
        <label className="toggle-label">
          <input type="checkbox" checked={useRemoteGpu} onChange={e => setUseRemoteGpu(e.target.checked)} />
          ☁️ Cloud GPU
        </label>
      </div>

      {useRemoteGpu && (
        <div className="cloud-mode-panel" id="cloud-mode-panel">
          <input type="text" className="input-sm" value={remoteGpuUrl} onChange={e => setRemoteGpuUrl(e.target.value)} placeholder="Paste Colab/Cloud URL here..." style={{ width: '100%' }} />

          <div className="drive-path-row" id="drive-path-row" style={{ marginTop: 6 }}>
            <span className="ctrl-label" style={{ fontSize: '11px', opacity: 0.7, marginBottom: 2 }}>📂 Google Drive Video Path</span>
            <input type="text" className="input-sm" value={driveVideoPath} onChange={e => setDriveVideoPath(e.target.value)} placeholder="/content/drive/MyDrive/video.mp4" style={{ width: '100%' }} />
            <button className="btn-sm" onClick={listDriveVideos} title="List Drive Videos">📂 List</button>
            {driveVideoList.length > 0 && (
              <div className="drive-video-list" id="drive-video-list">
                {driveVideoList.map(v => (
                  <span key={v.path} className="drive-video-item" onClick={() => setDriveVideoPath(v.path)} title={v.path}>
                    📄 {v.name} ({v.size_mb}MB)
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

