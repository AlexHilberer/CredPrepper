import { TYPE_DETAILS, TYPE_LABELS } from '../../questionTypes.js';
import Segmented from '../Segmented.jsx';

/** Radio pills for the five question types, a line about the chosen one and a button for its example. */
export default function TypeSwitcher({ value, onChange, onShowExample }) {
  const options = Object.entries(TYPE_LABELS).map(([type, label]) => ({
    value: type,
    label: <><span className="type-symbol" aria-hidden="true">{TYPE_DETAILS[type].symbol}</span> {label}</>,
  }));
  return (
    <div className="type-switcher">
      <div className="type-switcher-scroll">
        <Segmented label="Question type" options={options} value={value} onChange={onChange} />
      </div>
      <p className="type-description">
        {TYPE_DETAILS[value].description}{' '}
        <button type="button" className="link-button" onClick={onShowExample}>See an example</button>
      </p>
      {value === 'answer_reveal' && (
        <p className="note" role="note">Hotspot questions are not graded automatically. Prefer choices, dropdowns, statements or drag &amp; drop when the answer fits one of them.</p>
      )}
    </div>
  );
}
