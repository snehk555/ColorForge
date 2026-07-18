/**
 * ═══════════════════════════════════════════════════════
 * ColorGradingToggle — Top bar button to open/close grading panel
 * ═══════════════════════════════════════════════════════
 */
export default function ColorGradingToggle({ gradingOpen, onToggle }) {
  return (
    <button
      className={`icon-btn${gradingOpen ? ' btn-active-grade' : ''}`}
      onClick={onToggle}
      title="Color Grading Panel"
      style={{
        fontSize: 10,
        padding: '3px 8px',
        color: gradingOpen ? '#f59e0b' : '',
        transition: 'all 0.2s',
      }}
    >
      <i className="ri-palette-line"></i> Grade {gradingOpen && '🎨'}
    </button>
  )
}
