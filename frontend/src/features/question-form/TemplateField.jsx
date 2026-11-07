import { useRef } from 'react';
import Segmented from '../../shared/ui/Segmented.jsx';
import { Field } from '../../shared/ui/FormBits.jsx';

const LAYOUT_LABELS = { rows: 'One per row', code: 'Inside code', prose: 'Inside text' };

export function LayoutPicker({ value, onChange }) {
  return <Segmented label="Layout" options={Object.entries(LAYOUT_LABELS)} value={value} onChange={onChange} />;
}

export function TemplateField({ layout, value, onChange, onInsert, insertLabel, error }) {
  const textarea = useRef(null);
  const hint =
    layout === 'code'
      ? 'Paste the code, then put the cursor where an answer goes and insert a placeholder.'
      : 'Write the sentence, then put the cursor where an answer goes and insert a placeholder.';
  return (
    <Field id="editor-template" label="Template" hint={hint} error={error} isRequired>
      {control => (
        <>
          <textarea
            {...control}
            ref={textarea}
            className={`editor-textarea ${layout === 'code' ? 'is-code' : ''}`}
            rows={layout === 'code' ? 8 : 4}
            value={value}
            onChange={event => onChange(event.target.value)}
            spellCheck={layout !== 'code'}
          />
          <button
            type="button"
            className="add-button"
            onClick={() => onInsert(textarea.current?.selectionStart ?? value.length)}
          >
            + {insertLabel} at cursor
          </button>
        </>
      )}
    </Field>
  );
}
