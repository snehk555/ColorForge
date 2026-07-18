// ═══════════════════════════════════════════════════════════
// GPUExportPanel.jsx — Cloud GPU Export Panel
// Ported from DynamicMode dyn_cloud_export.js
// ═══════════════════════════════════════════════════════════
import React from 'react'

export default function GPUExportPanel({ cloudExport, cloudTracking }) {
  const {
    gpuExportVisible, setGpuExportVisible,
    gpuEngine, setGpuEngine, gpuCodec, setGpuCodec,
    gpuQuality, setGpuQuality, gpuSaveTo, setGpuSaveTo,
    gpuDriveFolder, setGpuDriveFolder, gpuExportVideoPath, setGpuExportVideoPath,
    startSmartExport, cancelExport
  } = cloudExport

  if (!gpuExportVisible) return (
    <button className="btn-sm" onClick={() => setGpuExportVisible(true)} id="gpu-export-toggle">
      <i className="ri-cpu-line"></i> GPU
    </button>
  )

  return (
    <div className="gpu-export-panel" id="gpu-export-panel">
      <div className="panel-header">
        <span>☁️ GPU Export</span>
        <button className="btn-sm" onClick={() => setGpuExportVisible(false)}>✕</button>
      </div>

      <div className="panel-section">
        <label>Engine: <select className="select-sm" value={gpuEngine} onChange={e => setGpuEngine(e.target.value)}>
          <option value="cloud">☁️ Cloud GPU</option>
          <option value="local">💻 Local CPU</option>
        </select></label>

        <label>Codec: <select className="select-sm" value={gpuCodec} onChange={e => setGpuCodec(e.target.value)}>
          <option value="h264">H.264</option>
          <option value="h265">H.265</option>
          <option value="vp9">VP9</option>
        </select></label>

        <label>Quality: <select className="select-sm" value={gpuQuality} onChange={e => setGpuQuality(e.target.value)}>
          <option value="draft">Draft</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
          <option value="ultra">Ultra</option>
        </select></label>

        <label>Save To: <select className="select-sm" value={gpuSaveTo} onChange={e => setGpuSaveTo(e.target.value)}>
          <option value="drive">Google Drive</option>
          <option value="local">Local Download</option>
        </select></label>

        {gpuSaveTo === 'drive' && (
          <label>Drive Folder: <input type="text" className="input-sm" value={gpuDriveFolder} onChange={e => setGpuDriveFolder(e.target.value)} placeholder="FrameRiot_Exports" /></label>
        )}

        <label>Video Path (Drive): <input type="text" className="input-sm" value={gpuExportVideoPath} onChange={e => setGpuExportVideoPath(e.target.value)} placeholder="/content/drive/MyDrive/video.mp4" /></label>
      </div>

      <div className="control-row">
        <button className="btn-accent" onClick={() => startSmartExport(cloudTracking?.remoteGpuUrl)}>
          <i className="ri-upload-cloud-2-line"></i> GPU Export
        </button>
        <button className="btn-sm btn-danger" onClick={cancelExport} title="Cancel Export">
          <i className="ri-stop-circle-line"></i>
        </button>
      </div>
    </div>
  )
}
