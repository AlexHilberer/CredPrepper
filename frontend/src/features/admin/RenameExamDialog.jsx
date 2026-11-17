import { useState } from 'react';
import useAction from '../../shared/hooks/useAction.js';
import { api } from '../../shared/lib/api.js';
import FormDialog from '../../shared/ui/FormDialog.jsx';
import { Field } from '../../shared/ui/FormBits.jsx';
import { renameChanges } from './examRename.js';

/** Changes an exam's code and title (admins); its address and questions stay as they are. */
export default function RenameExamDialog({ exam, onClose, onSaved }) {
  const [form, setForm] = useState({ code: exam.code, title: exam.title });
  const changes = renameChanges(exam, form);
  const save = useAction(async () => {
    await api.updateExam(exam.slug, changes);
    onSaved();
  });

  return (
    <FormDialog
      title={`Rename ${exam.code}`}
      onClose={onClose}
      onSubmit={save.run}
      isBusy={save.isBusy}
      error={save.fields.form ? save.error : null}
      submitLabel="Save"
      isDisabled={!changes}
    >
      <Field label="Code" error={save.fields.code} isRequired>
        {control => (
          <input
            {...control}
            className="editor-input"
            value={form.code}
            onChange={event => setForm({ ...form, code: event.target.value })}
            autoFocus
          />
        )}
      </Field>
      <Field label="Title" error={save.fields.title} isRequired>
        {control => (
          <input
            {...control}
            className="editor-input"
            value={form.title}
            onChange={event => setForm({ ...form, title: event.target.value })}
          />
        )}
      </Field>
      <p className="hint">
        The page address and all questions stay as they are. PDFs of this exam are rebuilt with the new name.
      </p>
    </FormDialog>
  );
}
