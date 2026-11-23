import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import useAction from '../../shared/hooks/useAction.js';
import { formatDateTime } from '../../shared/lib/format.js';
import { Field } from '../../shared/ui/FormBits.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import Chip from '../../shared/ui/Chip.jsx';
import FlagReason from '../../domain/question/FlagReason.jsx';
import { flagKindLabel, MAX_TEXT, validateFlag } from '../../domain/question/flags.js';

function EditForm({ flag, examSlug, onSaved, onCancel }) {
  const [form, setForm] = useState({ reason: flag.reason, link: flag.link ?? '' });
  const [errors, setErrors] = useState({});
  const saving = useAction(async () => {
    onSaved(await api.editFlag(examSlug, flag.id, { reason: form.reason.trim(), link: form.link.trim() }));
  });

  async function submit(event) {
    event.preventDefault();
    const found = validateFlag({ kind: flag.kind, ...form });
    setErrors(found);
    if (!Object.keys(found).length) await saving.run();
  }

  const fields = saving.fields ?? {};
  return (
    <form className="flag-edit" onSubmit={submit}>
      <Field label="Why do you think so?" isRequired error={errors.reason ?? fields.reason}>
        {control => (
          <>
            <textarea
              {...control}
              className="editor-textarea"
              rows={5}
              maxLength={MAX_TEXT}
              value={form.reason}
              onChange={event => setForm({ ...form, reason: event.target.value })}
            />
            <span className="hint">
              {form.reason.trim().length} / {MAX_TEXT}
            </span>
          </>
        )}
      </Field>
      <Field label="Link with proof" error={errors.link ?? fields.link}>
        {control => (
          <input
            {...control}
            className="editor-input"
            type="url"
            inputMode="url"
            placeholder="https://learn.microsoft.com/..."
            value={form.link}
            onChange={event => setForm({ ...form, link: event.target.value })}
          />
        )}
      </Field>
      {!saving.fields && <ErrorNote error={saving.error} />}
      <div className="flag-reply-actions">
        <button type="button" className="button button-text" onClick={onCancel} disabled={saving.isBusy}>
          Cancel
        </button>
        <button type="submit" className="button button-primary" disabled={saving.isBusy}>
          {saving.isBusy ? 'Saving…' : 'Save'}
        </button>
      </div>
    </form>
  );
}

/** What was reported, with an Edit form while the flag is open and the viewer is its owner. */
export default function AppealCard({ flag, examSlug, canEdit, onSaved }) {
  const [isEditing, setIsEditing] = useState(false);
  return (
    <section className="exam-panel flag-appeal">
      <div className="flag-item-head">
        <h2 className="panel-title">{canEdit ? 'Your appeal' : 'The appeal'}</h2>
        <Chip tone="danger">{flagKindLabel(flag.kind)}</Chip>
        {canEdit && !isEditing && (
          <button type="button" className="button button-text flag-appeal-edit" onClick={() => setIsEditing(true)}>
            Edit
          </button>
        )}
      </div>
      {isEditing ? (
        <EditForm
          flag={flag}
          examSlug={examSlug}
          onSaved={saved => {
            onSaved(saved);
            setIsEditing(false);
          }}
          onCancel={() => setIsEditing(false)}
        />
      ) : (
        <>
          <FlagReason flag={flag} />
          <span className="hint">
            Sent {formatDateTime(flag.created_at)}
            {flag.edited_at ? ` · edited ${formatDateTime(flag.edited_at)}` : ''}
          </span>
        </>
      )}
    </section>
  );
}
