import { TYPE_DETAILS, TYPE_LABELS } from '../../domain/question/questionTypes.js';
import Segmented from '../../shared/ui/Segmented.jsx';

/** Radio pills for the five question types and a line about the chosen one. */
export default function TypeSwitcher({ value, onChange }) {
  const options = Object.entries(TYPE_LABELS).map(([type, label]) => ({
    value: type,
    label: (
      <>
        <span className="type-symbol" aria-hidden="true">
          {TYPE_DETAILS[type].symbol}
        </span>{' '}
        {label}
      </>
    ),
  }));
  return (
    <div className="type-switcher">
      <div className="type-switcher-scroll">
        <Segmented label="Question type" options={options} value={value} onChange={onChange} />
      </div>
      <p className="type-description">{TYPE_DETAILS[value].description}</p>
      {value === 'answer_reveal' && (
        <p className="note" role="note">
          Custom questions are not graded automatically. Prefer choices, dropdowns, statements or drag &amp; drop when
          the answer fits one of them.
        </p>
      )}
    </div>
  );
}
