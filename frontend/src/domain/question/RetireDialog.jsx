import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import useAction from '../../shared/hooks/useAction.js';
import Dialog from '../../shared/ui/Dialog.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import { Field } from '../../shared/ui/FormBits.jsx';

/** Retires a question, optionally with the reason users will see. */
export default function RetireDialog({ question, onRetired, onClose }) {
  const [reason, setReason] = useState('');
  const retire = useAction({ label: 'Retiring the question', success: 'Question retired.' }, async () => {
    await api.retireQuestion(question.id, true, reason.trim(), question.version);
    onRetired(question);
    onClose();
  });

  return (
    <Dialog title={`Retire question ${question.number}?`} onClose={onClose} isBusy={retire.isBusy}>
      <form
        className="dialog-form"
        onSubmit={event => {
          event.preventDefault();
          retire.run();
        }}
      >
        <div className="dialog-body">
          <p>A retired question stays in the bank but is not used in practice or exams.</p>
          <Field label="Why is it retired?" hint="Optional.">
            {control => (
              <textarea
                {...control}
                className="editor-textarea"
                rows={3}
                value={reason}
                onChange={event => setReason(event.target.value)}
              />
            )}
          </Field>
          <ErrorNote error={retire.error} />
        </div>
        <footer className="dialog-footer dialog-footer-end">
          <button type="button" className="button button-text" onClick={onClose} disabled={retire.isBusy}>
            Cancel
          </button>
          <button type="submit" className="button button-primary" disabled={retire.isBusy}>
            {retire.isBusy ? 'Retiring…' : 'Retire'}
          </button>
        </footer>
      </form>
    </Dialog>
  );
}
