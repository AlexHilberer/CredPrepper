import useAction from '../hooks/useAction.js';
import Dialog from './Dialog.jsx';
import ErrorNote from './ErrorNote.jsx';

/**
 * Asks before a destructive action; `actionLabel` and `successMessage` turn on banners for it;
 * `onConfirm` may be async, a failure stays in the dialog and success closes it; `extraAction` is
 * an optional extra footer button.
 */
export default function ConfirmDialog({
  title,
  message,
  confirmLabel = 'Delete',
  extraAction = null,
  actionLabel,
  successMessage,
  onConfirm,
  onClose,
}) {
  const confirm = useAction({ label: actionLabel, success: successMessage }, async () => {
    await onConfirm();
    onClose();
  });
  return (
    <Dialog title={title} onClose={onClose} isBusy={confirm.isBusy}>
      <div className="dialog-body">
        <p>{message}</p>
        <ErrorNote error={confirm.error} />
      </div>
      <footer className="dialog-footer dialog-footer-end">
        {extraAction}
        <button type="button" className="button button-text" onClick={onClose} disabled={confirm.isBusy}>
          Cancel
        </button>
        <button type="button" className="button button-danger" onClick={confirm.run} disabled={confirm.isBusy}>
          {confirm.isBusy ? 'Working…' : confirmLabel}
        </button>
      </footer>
    </Dialog>
  );
}
