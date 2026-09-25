import { useRef } from 'react';
import { Field } from './FormBits.jsx';

const LAYOUT_LABELS = { rows: 'One per row', code: 'Inside code', prose: 'Inside text' };

export function LayoutPicker({ value, onChange }) {
  return (
    <div className="segmented" role="radiogroup" aria-label="Layout">
      {Object.entries(LAYOUT_LABELS).map(([layout, label]) => (
        <label key={layout} className={value === layout ? 'is-active' : ''}>
          <input type="radio" name="layout" value={layout} checked={value === layout} onChange={() => onChange(layout)} />
          {label}
        </label>
      ))}
    </div>
  );
}

export function TemplateField({ layout, value, onChange, onInsert, insertLabel, error }) {
  const textarea = useRef(null);
  const hint = layout === 'code'
    ? 'Paste the code, then put the cursor where an answer goes and insert a placeholder.'
    : 'Write the sentence, then put the cursor where an answer goes and insert a placeholder.';
  return (
    <Field label="Template" hint={hint} error={error} isRequired>
      <textarea
        ref={textarea}
        className={`editor-textarea ${layout === 'code' ? 'is-code' : ''}`}
        rows={layout === 'code' ? 8 : 4}
        value={value}
        aria-label="Template"
        onChange={event => onChange(event.target.value)}
        spellCheck={layout !== 'code'}
      />
      <button type="button" className="add-button" onClick={() => onInsert(textarea.current?.selectionStart ?? value.length)}>+ {insertLabel} at cursor</button>
    </Field>
  );
}
