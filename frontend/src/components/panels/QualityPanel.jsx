import useAppStore from '../../store/useAppStore'

const QualityPanel = ({ ce }) => {
  const {
    gpuPanelOpen,
    encoderMode, setEncoderMode,
    resSelect, setResSelect,
    qualityOverrides, setQualityOverrides,
    qualityPreset, setQualityPreset,
    presetSelect, setPresetSelect,
    customCrf, setCustomCrf,
    customRes, setCustomRes,
    showToast
  } = useAppStore()

  if (!gpuPanelOpen) return null

  return (
    <div className="controls-bar" id="quality-panel" style={{ background: 'linear-gradient(135deg,#0a1628,#0d1117)', border: '1px solid rgba(56,189,248,0.2)', flexWrap: 'wrap', gap: 6 }}>
      <div className="ctrl-group"><span className="ctrl-label" style={{ color: '#38bdf8' }}><i className="ri-settings-3-line"></i> Quality</span></div>
      <div className="ctrl-div"></div>

      {/* ENGINE */}
      <div className="ctrl-group">
        <span className="ctrl-label" title="Choose where to encode">Engine</span>
        <select className="ctrl-select" value={encoderMode} title="Auto = GPU if available, else CPU." onChange={e => {
          const v = e.target.value;
          setEncoderMode(v);
          if (v === 'cloud') ce.setGpuEngine('cloud');
          else ce.setGpuEngine('local');
          const labels = { auto: '⚡ Auto (GPU→CPU fallback)', cpu: '💻 Local CPU (x264)', gpu: '🎮 Local GPU (NVENC)', cloud: '☁️ Cloud GPU (Colab)' };
          showToast(`Engine → ${labels[v] || v}`, 'info');
        }}>
          <option value="auto">⚡ Auto</option>
          <option value="cpu">💻 Local CPU</option>
          <option value="gpu">🎮 Local GPU</option>
          <option value="cloud">☁️ Cloud GPU</option>
        </select>
      </div>
      <div className="ctrl-div"></div>

      {/* ──── CLOUD GPU SETTINGS ──── */}
      {encoderMode === 'cloud' && (
        <>
          <div className="ctrl-group">
            <span className="ctrl-label" title="Video codec for cloud encoding.">Codec</span>
            <select className="ctrl-select" value={ce.gpuCodec} onChange={e => { ce.setGpuCodec(e.target.value); showToast(`Cloud Codec → ${e.target.value === 'h265' ? 'H.265 HEVC' : 'H.264'}`, 'info'); }}>
              <option value="h264">H.264</option><option value="h265">H.265 HEVC</option>
            </select>
          </div>
          <div className="ctrl-div"></div>
          <div className="ctrl-group">
            <span className="ctrl-label" title="Quality preset for cloud export.">Quality</span>
            <select className="ctrl-select" value={ce.gpuQuality} onChange={e => { ce.setGpuQuality(e.target.value); showToast(`Cloud Quality → ${e.target.value}`, 'info'); }}>
              <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="ultra">Ultra</option>
            </select>
          </div>
          <div className="ctrl-div"></div>
          <div className="ctrl-group">
            <span className="ctrl-label" title="Output resolution.">Res</span>
            <select className="ctrl-select" value={resSelect} onChange={e => { setResSelect(e.target.value); showToast(`Cloud Resolution → ${e.target.value || 'Source'}`, 'info'); }}>
              <option value="">Source</option><option value="720p">720p</option><option value="1080p">1080p</option><option value="1440p">1440p</option><option value="4k">4K</option><option value="8k">8K</option>
            </select>
          </div>
          <div className="ctrl-div"></div>
          <div className="ctrl-group">
            <span className="ctrl-label" title="Where to save the exported file.">Save</span>
            <select className="ctrl-select" value={ce.gpuSaveTo} onChange={e => { ce.setGpuSaveTo(e.target.value); showToast(`Save → ${e.target.value === 'drive' ? 'Google Drive' : 'Download'}`, 'info'); }}>
              <option value="drive">📁 Drive</option><option value="download">📥 Download</option>
            </select>
          </div>
          <div className="ctrl-div"></div>
          {ce.gpuSaveTo === 'drive' && (
            <>
              <div className="ctrl-group">
                <span className="ctrl-label" title="Google Drive folder name.">Folder</span>
                <input type="text" className="ctrl-input" value={ce.gpuDriveFolder} onChange={e => ce.setGpuDriveFolder(e.target.value)} title="Drive folder name" style={{ width: 130, fontSize: 10 }} />
              </div>
              <div className="ctrl-div"></div>
            </>
          )}
          <div className="ctrl-group" style={{ flexGrow: 1 }}>
            <span className="ctrl-label" title="Path to source video on Google Drive.">Source</span>
            <input type="text" className="ctrl-input" value={ce.gpuExportVideoPath} onChange={e => ce.setGpuExportVideoPath(e.target.value)} placeholder="Drive video path" title="Google Drive path to source video" style={{ flexGrow: 1, fontSize: 10, borderColor: 'rgba(56,189,248,0.3)' }} />
          </div>
        </>
      )}

      {/* ──── LOCAL (AUTO / CPU / GPU) SETTINGS ──── */}
      {encoderMode !== 'cloud' && (
        <>
          {/* CODEC */}
          <div className="ctrl-group">
            <span className="ctrl-label" title="Video codec.">Codec</span>
            <select className="ctrl-select" value={qualityOverrides?.codec || 'h264'} onChange={e => {
              setQualityOverrides({ ...qualityOverrides, codec: e.target.value });
              showToast(`Codec → ${e.target.value === 'h265' ? 'H.265 HEVC (GPU)' : 'H.264 AVC'}`, 'info');
            }}>
              <option value="h264">H.264 (AVC)</option>
              {(encoderMode === 'gpu' || encoderMode === 'auto') && <option value="h265">H.265 (HEVC)</option>}
            </select>
          </div>
          <div className="ctrl-div"></div>

          {/* QUALITY PRESET */}
          <div className="ctrl-group">
            <span className="ctrl-label" title="Quality preset.">Preset</span>
            <select className="ctrl-select" value={qualityPreset} onChange={e => {
              setQualityPreset(e.target.value);
              const info = { low: 'Fast, small file', medium: 'Balanced', high: 'High quality', ultra: 'Best quality, large file', custom: 'Manual CRF/speed control' };
              showToast(`Quality → ${e.target.value.toUpperCase()} (${info[e.target.value] || ''})`, 'info');
            }}>
              <option value="low">Low {encoderMode === 'cpu' ? '(CRF 28)' : '(QP 30)'}</option>
              <option value="medium">Medium {encoderMode === 'cpu' ? '(CRF 23)' : '(QP 24)'}</option>
              <option value="high">High {encoderMode === 'cpu' ? '(CRF 18)' : '(QP 20)'}</option>
              <option value="ultra">Ultra {encoderMode === 'cpu' ? '(CRF 10)' : '(QP 15)'}</option>
              {encoderMode === 'cpu' && <option value="custom">Custom</option>}
            </select>
          </div>
          <div className="ctrl-div"></div>

          {/* CPU CUSTOM: SPEED + CRF */}
          {encoderMode === 'cpu' && qualityPreset === 'custom' && (
            <>
              <div className="ctrl-group">
                <span className="ctrl-label" title="Encoding speed preset.">Speed</span>
                <select className="ctrl-select" value={presetSelect} onChange={e => { setPresetSelect(e.target.value); showToast(`Speed → ${e.target.value}`, 'info'); }}>
                  <option value="ultrafast">Ultrafast</option><option value="fast">Fast</option><option value="medium">Medium</option><option value="slow">Slow</option><option value="slower">Slower</option>
                </select>
              </div>
              <div className="ctrl-div"></div>
              <div className="ctrl-group">
                <span className="ctrl-label" title="Constant Rate Factor (0-51).">CRF</span>
                <input type="number" className="ctrl-input" value={customCrf} onChange={e => { setCustomCrf(e.target.value); showToast(`CRF → ${e.target.value}`, 'info'); }} min="0" max="51" style={{ width: 40 }} />
              </div>
              <div className="ctrl-div"></div>
            </>
          )}

          {/* RESOLUTION */}
          <div className="ctrl-group">
            <span className="ctrl-label" title="Output resolution.">Res</span>
            <select className="ctrl-select" value={resSelect} onChange={e => {
              setResSelect(e.target.value);
              showToast(`Resolution → ${e.target.value || 'Source (original)'}`, 'info');
            }}>
              <option value="">Source</option><option value="720p">720p</option><option value="1080p">1080p</option><option value="1440p">1440p</option><option value="4k">4K</option><option value="8k">8K</option><option value="custom">Custom</option>
            </select>
          </div>

          {resSelect === 'custom' && (
            <>
              <div className="ctrl-div"></div>
              <div className="ctrl-group">
                <input type="text" className="ctrl-input" value={customRes} onChange={e => setCustomRes(e.target.value)} placeholder="WxH" title="Enter custom resolution" style={{ width: 60 }} />
              </div>
            </>
          )}
        </>
      )}
    </div>
  )
}

export default QualityPanel
