import { useId } from 'react';

/** Pill-shaped radio group; `options` are `[value, label]` pairs or `{ value, label, isDisabled }`. */
export default function Segmented({ label, options, value, onChange }) {
  const name = useId();
  return (
    <div className="segmented" role="radiogroup" aria-label={label}>
      {options.map(option => {
        const {
          value: choice,
          label: text,
          isDisabled = false,
        } = Array.isArray(option) ? { value: option[0], label: option[1] } : option;
        return (
          <label key={choice} className={value === choice ? 'is-active' : ''}>
            <input
              type="radio"
              name={name}
              value={choice}
              checked={value === choice}
              onChange={() => onChange(choice)}
              disabled={isDisabled}
            />
            {text}
          </label>
        );
      })}
    </div>
  );
}
