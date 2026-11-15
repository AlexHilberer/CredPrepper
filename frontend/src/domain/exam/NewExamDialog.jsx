import { useState } from 'react';
import useAction from '../../shared/hooks/useAction.js';
import { api } from '../../shared/lib/api.js';
import Dialog from '../../shared/ui/Dialog.jsx';
import { AddButton, DialogFooter, Field, FieldError, MoveButtons, RemoveButton } from '../../shared/ui/FormBits.jsx';
import MarkdownField from '../../shared/ui/MarkdownField.jsx';
import { move, removeAt, replaceAt } from '../../shared/lib/listOps.js';

const EMPTY_EXAM = { code: '', title: '', official_url: '', description: '', areas: [''] };

export default function NewExamDialog({ provider, onClose, onCreated }) {
  const [exam, setExam] = useState(EMPTY_EXAM);
  const update = patch => setExam(current => ({ ...current, ...patch }));
  const save = useAction(async () =>
    onCreated(
      await api.createExam({ ...exam, provider: provider.slug, areas: exam.areas.filter(area => area.trim()) }),
    ),
  );
  const errors = save.fields;

  return (
    <Dialog title={`New ${provider.name} exam`} onClose={onClose} isBusy={save.isBusy}>
      <form
        className="dialog-form"
        onSubmit={event => {
          event.preventDefault();
          save.run();
        }}
        noValidate
      >
        <div className="dialog-body">
          <div className="form-row">
            <Field label="Code" error={errors.code} isRequired>
              {control => (
                <input
                  {...control}
                  className="editor-input"
                  value={exam.code}
                  onChange={event => update({ code: event.target.value })}
                  placeholder="TA-004"
                  autoFocus
                />
              )}
            </Field>
            <Field label="Title" error={errors.title} isRequired>
              {control => (
                <input
                  {...control}
                  className="editor-input"
                  value={exam.title}
                  onChange={event => update({ title: event.target.value })}
                  placeholder="Terraform Associate"
                />
              )}
            </Field>
          </div>
          <Field label="Official exam page" error={errors.official_url}>
            {control => (
              <input
                {...control}
                className="editor-input"
                value={exam.official_url}
                onChange={event => update({ official_url: event.target.value })}
                placeholder="https://…"
              />
            )}
          </Field>
          <MarkdownField
            label="Description"
            value={exam.description}
            onChange={description => update({ description })}
            error={errors.description}
            rows={4}
          />
          <Field
            label="Areas"
            hint="The sections of the exam. Every question belongs to one."
            error={errors.areas}
            isRequired
          >
            {exam.areas.map((area, index) => (
              <div key={index} className="editor-row">
                <input
                  className="editor-input"
                  value={area}
                  onChange={event => update({ areas: replaceAt(exam.areas, index, event.target.value) })}
                  aria-label={`Area ${index + 1}`}
                  placeholder={`Area ${index + 1}`}
                />
                <MoveButtons
                  index={index}
                  count={exam.areas.length}
                  className="row-remove"
                  onMove={offset => update({ areas: move(exam.areas, index, offset) })}
                />
                <RemoveButton
                  label="Remove area"
                  onClick={() => update({ areas: removeAt(exam.areas, index) })}
                  isDisabled={exam.areas.length <= 1}
                />
              </div>
            ))}
            <AddButton onClick={() => update({ areas: [...exam.areas, ''] })}>Area</AddButton>
          </Field>
          <FieldError message={errors.provider ?? errors.form} />
        </div>
        <DialogFooter onClose={onClose} isBusy={save.isBusy} submitLabel="Create exam" busyLabel="Creating…" />
      </form>
    </Dialog>
  );
}
