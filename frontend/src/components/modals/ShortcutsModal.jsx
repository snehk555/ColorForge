import useAppStore from '../../store/useAppStore'

const ShortcutsModal = () => {
  const { shortcutsOpen, setShortcutsOpen } = useAppStore()

  if (!shortcutsOpen) return null;

  const shortcuts = [
    ['Space', 'Play / Pause'], ['Q / E', 'Seek ±'], ['← →', 'Nudge box X'], 
    ['↑ ↓', 'Nudge box Y'], ['S', 'Add Keyframe'], ['D', 'Delete nearest KF'], 
    ['[ ]', 'Prev/Next KF'], ['+ / -', 'Resize box ±5%'], ['Shift++ / Shift+-', 'Resize ±1%'], 
    ['F', 'Full-width box'], ['C', 'Center box'], ['1 / 2 / 3', 'Aspect 9:16 / 4:5 / 1:1'], 
    ['J', 'Start = now'], ['K', 'End = now'], ['Z', 'Undo'], ['Y', 'Redo'], 
    ['Ctrl+C', 'Copy KF'], ['Ctrl+V', 'Paste KF'], ['?', 'Toggle shortcuts']
  ];

  return (
    <div 
      style={{ position: 'fixed', top: 0, left: 0, right: 0, bottom: 0, background: 'rgba(0,0,0,0.75)', zIndex: 999, display: 'flex', alignItems: 'center', justifyContent: 'center' }} 
      onClick={() => setShortcutsOpen(false)}
    >
      <div 
        style={{ background: '#1a1a2e', border: '1px solid rgba(0,229,255,0.3)', borderRadius: 12, padding: '20px 28px', maxWidth: 520, color: '#e0e0e0', fontSize: 11 }} 
        onClick={e => e.stopPropagation()}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
          <span style={{ fontSize: 14, fontWeight: 700, color: '#38bdf8' }}>⌨ Keyboard Shortcuts</span>
          <button onClick={() => setShortcutsOpen(false)} style={{ background: 'none', border: 'none', color: '#fff', fontSize: 16, cursor: 'pointer' }}>✕</button>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '6px 24px', fontSize: 11 }}>
          {shortcuts.map(([k, v], i) => (
            <div key={i} style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
              <span style={{ minWidth: 80, textAlign: 'center', fontSize: 10, padding: '1px 4px', background: '#111', borderRadius: 3, border: '1px solid #333', color: '#38bdf8', fontFamily: 'monospace' }}>{k}</span>
              <span style={{ color: '#aaa' }}>{v}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default ShortcutsModal;