import useAppStore from '../../store/useAppStore'

const InfoBar = () => {
  const { videoRef, canvasRef, dynCropBox } = useAppStore()

  return (
    <div className="info-bar">
      <span className="info-item"><span className="dot dot-cyan"></span> Source: {videoRef.current?.videoWidth || '—'}×{videoRef.current?.videoHeight || '—'}</span>
      <span className="info-item"><span className="dot dot-purple"></span> Render: {canvasRef.current?.width || '—'}×{canvasRef.current?.height || '—'}</span>
      <span className="info-item"><span className="dot dot-green"></span> Box: {dynCropBox ? `${Math.round(dynCropBox.w)}×${Math.round(dynCropBox.h)}` : 'None'}</span>
      <span className="info-item kbd-hints">
        <span className="kbd">Q</span><span className="kbd">E</span> Seek
        <span className="kbd">←→</span> Box
        <span className="kbd">S</span> KF
        <span className="kbd">+/-</span> Size
        <span className="kbd">F</span> Full
        <span className="kbd">C</span> Center
        <span className="kbd">1-3</span> Aspect
      </span>
    </div>
  )
}

export default InfoBar
