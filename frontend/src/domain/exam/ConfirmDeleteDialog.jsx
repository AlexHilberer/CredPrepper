import { useState } from 'react';
import Dialog from '../../shared/ui/Dialog.jsx';
import useAction from '../../shared/hooks/useAction.js';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import { DialogFooter } from '../../shared/ui/FormBits.jsx';

/**
 * Asks the admin to type `confirmText` before running `onConfirm`; `warning` says what happens,
 * `actionLabel` names the button.
 */
export default function ConfirmDeleteDialog({
  title,
  confirmText,
  onConfirm,
  onClose,
  children,
  warning = 'This cannot be undone.',
  actionLabel = 'Delete',
}) {
  const [typed, setTyped] = useState('');
  const remove = useAction(onConfirm);

  return (
    <Dialog title={title} onClose={onClose} isBusy={remove.isBusy}>
      <form
        className="dialog-form"
        onSubmit={event => {
          event.preventDefault();
          remove.run();
        }}
      >
        <div className="dialog-body">
          <div className="delete-warning">
            {children}
            <p>{warning}</p>
          </div>
          <label className="editor-field">
            <span className="editor-label">
              Type <strong>{confirmText}</strong> to confirm
            </span>
            <input
              className="editor-input"
              value={typed}
              onChange={event => setTyped(event.target.value)}
              aria-label="Confirmation"
              autoFocus
              autoComplete="off"
            />
          </label>
          <ErrorNote error={remove.error} />
        </div>
        <DialogFooter
          onClose={onClose}
          isBusy={remove.isBusy}
          submitLabel={actionLabel}
          tone="danger"
          isDisabled={typed.trim() !== confirmText}
        />
      </form>
    </Dialog>
  );
}
