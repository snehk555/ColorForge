import MaskPreviewOverlay from '../grading/MaskPreviewOverlay'
import Sam3PointsOverlay from '../grading/Sam3PointsOverlay'
import useAppStore from '../../store/useAppStore'

const VideoRow = ({
  webglCanvasRef, previewRef,
  cg, sam3,
  onReady, orderedPreviewActive
}) => {
  const { videoRef, canvasRef, dynCropEnabled, setCurrentTime, setIsPlaying } = useAppStore()

  return (
    <div className="video-row">
      <div className="player-col">
        <div className="video-wrapper" id="video-wrapper"
          onClick={(e) => {
            if (cg.gradingPanelOpen && cg.maskMode === 'sam3') {
              const vid = videoRef.current
              if (!vid) return
              const rect = vid.getBoundingClientRect()
              const x = (e.clientX - rect.left) / rect.width * vid.videoWidth
              const y = (e.clientY - rect.top) / rect.height * vid.videoHeight
              sam3.addPoint(x, y, 1)
            }
          }}
          onContextMenu={(e) => {
            if (cg.gradingPanelOpen && cg.maskMode === 'sam3') {
              e.preventDefault()
              const vid = videoRef.current
              if (!vid) return
              const rect = vid.getBoundingClientRect()
              const x = (e.clientX - rect.left) / rect.width * vid.videoWidth
              const y = (e.clientY - rect.top) / rect.height * vid.videoHeight
              sam3.addPoint(x, y, 0)
            }
          }}
        >
          <video
            ref={videoRef}
            id="source-video"
            crossOrigin="anonymous"
            style={cg.gradingPanelOpen ? { opacity: 0 } : {}}
            onLoadedMetadata={onReady}
            onTimeUpdate={() => setCurrentTime(videoRef.current?.currentTime || 0)}
            onPlay={() => setIsPlaying(true)}
            onPause={() => setIsPlaying(false)}>
          </video>
          {/* WebGL graded canvas — replaces video display when grading is active */}
          <canvas
            ref={webglCanvasRef}
            id="webgl-grade-canvas"
            style={{
              opacity: cg.gradingPanelOpen ? 1 : 0,
              width: '100%', height: '100%',
              objectFit: 'contain',
              position: 'absolute', inset: 0,
              pointerEvents: 'none'
            }}
          />
          <canvas ref={canvasRef} id="crop-canvas" className={dynCropEnabled ? 'active' : ''} style={{ zIndex: 5 }}></canvas>
          <MaskPreviewOverlay maskDataUrl={cg.maskDataUrl} visible={cg.gradingPanelOpen && !!cg.currentMask} />
          <Sam3PointsOverlay
            points={sam3.sam3Points}
            videoRect={videoRef.current?.getBoundingClientRect()}
            videoNaturalW={videoRef.current?.videoWidth}
            videoNaturalH={videoRef.current?.videoHeight}
          />
        </div>
      </div>
      <div className="preview-col" id="preview-col">
        <div className="preview-label">
          <i className="ri-smartphone-line"></i>
          <span>{orderedPreviewActive ? 'Order Preview' : 'Preview'}</span>
        </div>
        <div className="preview-frame" id="preview-frame"><canvas ref={previewRef} id="preview-canvas"></canvas></div>
      </div>
    </div>
  )
}

export default VideoRow
