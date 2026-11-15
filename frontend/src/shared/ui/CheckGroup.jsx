import { toggleItem } from '../lib/listOps.js';

/**
 * A titled group of checkboxes; `options` are `{ value, label }` and `selected` the checked values. A
 * `label` may be any node.
 */
export default function CheckGroup({ title, options, selected, onChange }) {
  return (
    <fieldset className="filter-group">
      <legend>{title}</legend>
      {options.map(option => (
        <label key={option.value} className="filter-option">
          <input
            type="checkbox"
            checked={selected.includes(option.value)}
            onChange={() => onChange(toggleItem(selected, option.value))}
          />
          <span className="filter-label">{option.label}</span>
        </label>
      ))}
    </fieldset>
  );
}
