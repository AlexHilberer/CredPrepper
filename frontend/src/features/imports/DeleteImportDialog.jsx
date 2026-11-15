import { api } from '../../shared/lib/api.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';

/** Asks before an import is deleted; `onDeleted` runs once the server has done it. */
export default function DeleteImportDialog({ jobId, onDeleted, onClose }) {
  return (
    <ConfirmDialog
      title="Delete this import?"
      message="The file and the unreviewed questions are removed. Questions already added to an exam stay."
      actionLabel="Deleting the import"
      successMessage="Import deleted. Its files are removed in the background."
      onConfirm={async () => {
        await api.deleteImport(jobId);
        onDeleted();
      }}
      onClose={onClose}
    />
  );
}
