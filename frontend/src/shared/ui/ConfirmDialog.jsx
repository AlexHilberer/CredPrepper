import useAction from '../hooks/useAction.js';
import Dialog from './Dialog.jsx';
import ErrorNote from './ErrorNote.jsx';
import { DialogFooter } from './FormBits.jsx';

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
      <DialogFooter
        onClose={onClose}
        isBusy={confirm.isBusy}
        submitLabel={confirmLabel}
        tone="danger"
        onSubmit={confirm.run}
      >
        {extraAction}
      </DialogFooter>
    </Dialog>
  );
}
