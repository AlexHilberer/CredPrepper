import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import Dialog from '../../shared/ui/Dialog.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import { Field } from '../../shared/ui/FormBits.jsx';
import MarkdownField from '../../shared/ui/MarkdownField.jsx';
import useAction from '../../shared/hooks/useAction.js';

const KINDS = [
  ['case_study', 'Case study'],
  ['scenario', 'Scenario'],
];

/**
 * Edits the title, kind and text of a case study or scenario; its id stays, so the questions that
 * use it stay linked.
 */
export default function PanelEditDialog({ exam, panel, onSaved, onClose }) {
  const [title, setTitle] = useState(panel.title);
  const [kind, setKind] = useState(panel.kind);
  const [text, setText] = useState(panel.text);
  const save = useAction(
    { label: 'Saving the text', success: 'Saved. The PDFs of this exam are rebuilt the next time they are built.' },
    async () => {
      await api.updatePanel(exam, panel.id, { title, kind, text });
      onSaved();
      onClose();
    },
  );

  return (
    <Dialog title={`Edit ${panel.title}`} className="is-wide" onClose={onClose} isBusy={save.isBusy}>
      <form
        onSubmit={event => {
          event.preventDefault();
          save.run();
        }}
        noValidate
      >
        <div className="dialog-body">
          <p className="hint">
            {panel.questions} question{panel.questions === 1 ? '' : 's'} use this {panel.kind.replace('_', ' ')}; they
            stay linked whatever you change here.
          </p>
          <Field id="panel-title" label="Title" isRequired>
            {control => (
              <input
                {...control}
                className="editor-input"
                value={title}
                onChange={event => setTitle(event.target.value)}
                maxLength={255}
              />
            )}
          </Field>
          <Field id="panel-kind" label="Kind">
            {control => (
              <select {...control} value={kind} onChange={event => setKind(event.target.value)}>
                {KINDS.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <MarkdownField id="panel-text" label="Text" value={text} onChange={setText} rows={14} isRequired />
          {panel.is_html && (
            <p className="hint">This text was stored as HTML. It is shown as written here; saving keeps it as it is.</p>
          )}
          <ErrorNote error={save.error} />
        </div>
        <footer className="dialog-footer dialog-footer-end">
          <button type="button" className="button button-text" onClick={onClose} disabled={save.isBusy}>
            Cancel
          </button>
          <button
            type="submit"
            className="button button-primary"
            disabled={save.isBusy || !title.trim() || !text.trim()}
          >
            {save.isBusy ? 'Saving…' : 'Save'}
          </button>
        </footer>
      </form>
    </Dialog>
  );
}
