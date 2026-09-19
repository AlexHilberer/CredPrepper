import { TYPE_DETAILS, TYPE_LABELS } from '../../questionTypes.js';

export default function TypePicker({ value, onChange }) {
  return (
    <div className="type-picker" role="radiogroup" aria-label="Question type">
      {Object.entries(TYPE_LABELS).map(([type, label]) => (
        <label key={type} className={`type-card ${value === type ? 'is-selected' : ''}`}>
          <input type="radio" name="question-type" value={type} checked={value === type} onChange={() => onChange(type)} />
          <span className="type-symbol" aria-hidden="true">{TYPE_DETAILS[type].symbol}</span>
          <span className="type-name">{label}</span>
          <span className="type-description">{TYPE_DETAILS[type].description}</span>
        </label>
      ))}
    </div>
  );
}
