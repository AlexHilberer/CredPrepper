import { move } from '../../shared/lib/listOps.js';
import { AddButton, RemoveButton } from '../../shared/ui/FormBits.jsx';

const EXAMPLE = [
  'Describe cloud concepts',
  'Describe Azure architecture and services',
  'Describe Azure management and governance',
];

/** An extendable list of area names: one input per area, reorder and remove buttons, and a button to add one. */
export default function AreaList({ value, onChange, isRequired = false }) {
  const rows = value.length ? value : [''];
  return (
    <div className="area-list-editor">
      <ul className="area-edit-list">
        {rows.map((name, index) => (
          // eslint-disable-next-line react/no-array-index-key
          <li key={index}>
            <span className="area-number" aria-hidden="true">
              {index + 1}
            </span>
            <input
              className="editor-input"
              value={name}
              onChange={event =>
                onChange(rows.map((item, position) => (position === index ? event.target.value : item)))
              }
              aria-label={`Area ${index + 1} name`}
              placeholder={EXAMPLE[index] ?? 'Area name'}
              maxLength={255}
              required={isRequired && index === 0}
            />
            <button
              type="button"
              className="icon-button"
              onClick={() => onChange(move(rows, index, -1))}
              disabled={index === 0}
              aria-label={`Move area ${index + 1} up`}
            >
              ↑
            </button>
            <button
              type="button"
              className="icon-button"
              onClick={() => onChange(move(rows, index, 1))}
              disabled={index === rows.length - 1}
              aria-label={`Move area ${index + 1} down`}
            >
              ↓
            </button>
            <RemoveButton
              label={`Remove area ${index + 1}`}
              onClick={() => onChange(rows.filter((_, position) => position !== index))}
              isDisabled={rows.length === 1 && !name}
            />
          </li>
        ))}
      </ul>
      <div className="area-list-actions">
        <AddButton onClick={() => onChange([...rows, ''])}>Add area</AddButton>
        {rows.every(name => !name.trim()) && (
          <button type="button" className="add-button" onClick={() => onChange(EXAMPLE)}>
            Fill in the AZ-900 example
          </button>
        )}
      </div>
    </div>
  );
}
