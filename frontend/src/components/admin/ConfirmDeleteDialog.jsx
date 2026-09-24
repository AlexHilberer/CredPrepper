import { useState } from 'react';
import Dialog from '../Dialog.jsx';
import { FieldError } from '../editor/FormBits.jsx';

/** Asks the admin to type `confirmText` before running the irreversible `onConfirm`. */
export default function ConfirmDeleteDialog({ title, confirmText, onConfirm, onClose, children }) {
  const [typed, setTyped] = useState('');
  const [error, setError] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setIsDeleting(true);
    try {
      await onConfirm();
    } catch (deleteError) {
      setError(deleteError.message);
      setIsDeleting(false);
    }
  }

  return (
    <Dialog title={title} onClose={onClose} isBusy={isDeleting}>
      <form className="dialog-form" onSubmit={handleSubmit}>
        <div className="dialog-body">
          <div className="delete-warning">{children}<p>This cannot be undone.</p></div>
          <label className="editor-field">
            <span className="editor-label">Type <strong>{confirmText}</strong> to confirm</span>
            <input className="editor-input" value={typed} onChange={event => setTyped(event.target.value)} aria-label="Confirmation" autoFocus autoComplete="off" />
          </label>
          <FieldError message={error} />
        </div>
        <footer className="dialog-footer dialog-footer-end">
          <button type="button" className="button button-text" onClick={onClose} disabled={isDeleting}>Cancel</button>
          <button type="submit" className="button button-danger" disabled={isDeleting || typed.trim() !== confirmText}>{isDeleting ? 'Deleting…' : 'Delete'}</button>
        </footer>
      </form>
    </Dialog>
  );
}
