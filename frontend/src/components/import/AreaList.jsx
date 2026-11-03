import { move } from '../../listOps.js';

const EXAMPLE = ['Describe cloud concepts', 'Describe Azure architecture and services', 'Describe Azure management and governance'];

/** An extendable list of area names: one input per area, reorder and remove buttons, and a button to add one. */
export default function AreaList({ value, onChange, isRequired = false }) {
  const rows = value.length ? value : [''];
  const set = next => onChange(next);
  return (
    <div className="area-list-editor">
      <ul className="area-edit-list">
        {rows.map((name, index) => (
          // eslint-disable-next-line react/no-array-index-key
          <li key={index}>
            <input
              className="editor-input"
              value={name}
              onChange={event => set(rows.map((item, position) => (position === index ? event.target.value : item)))}
              aria-label={`Area ${index + 1} name`}
              placeholder={EXAMPLE[index] ?? 'Area name'}
              maxLength={255}
              required={isRequired && index === 0}
            />
            <button type="button" className="icon-button" onClick={() => set(move(rows, index, -1))} disabled={index === 0} aria-label={`Move area ${index + 1} up`}>↑</button>
            <button type="button" className="icon-button" onClick={() => set(move(rows, index, 1))} disabled={index === rows.length - 1} aria-label={`Move area ${index + 1} down`}>↓</button>
            <button type="button" className="card-action is-danger" onClick={() => set(rows.filter((_, position) => position !== index))} disabled={rows.length === 1 && !name}>Remove</button>
          </li>
        ))}
      </ul>
      <div className="area-list-actions">
        <button type="button" className="button button-text" onClick={() => set([...rows, ''])}>+ Add area</button>
        {rows.every(name => !name.trim()) && <button type="button" className="button button-text" onClick={() => set(EXAMPLE)}>Fill in the AZ-900 example</button>}
      </div>
    </div>
  );
}
