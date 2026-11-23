import { adjustments, resultLine } from './session.js';

export default function ResultPanel({ reported, isRemembered, onAdjust }) {
  return (
    <div className={`exam-panel cards-result is-${reported.outcome}`} role="status">
      <strong>{resultLine(reported, isRemembered)}</strong>
      <div className="cards-actions">
        {adjustments(reported.outcome).map(option => (
          <button
            key={option.label}
            type="button"
            className="button button-text"
            onClick={() => onAdjust(option.result)}
          >
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}
