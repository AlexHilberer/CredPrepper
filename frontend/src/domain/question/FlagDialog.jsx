import { analytics } from '../../shared/lib/usageEvents.js';
import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { FLAG_KINDS, MAX_TEXT, validateFlag } from './flags.js';
import Dialog from '../../shared/ui/Dialog.jsx';
import { Field, FieldError } from '../../shared/ui/FormBits.jsx';

export default function FlagDialog({ question, openKinds = [], onClose, onFlagged }) {
  const [form, setForm] = useState({ kind: '', reason: '', link: '' });
  const [errors, setErrors] = useState({});
  const [isSending, setIsSending] = useState(false);
  const change = patch => {
    setForm({ ...form, ...patch });
    setErrors(Object.fromEntries(Object.entries(errors).filter(([field]) => !(field in patch))));
  };

  async function submit(event) {
    event.preventDefault();
    const found = validateFlag(form);
    setErrors(found);
    if (Object.keys(found).length) return;
    setIsSending(true);
    try {
      await api.flagQuestion(question.id, { kind: form.kind, reason: form.reason.trim(), link: form.link.trim() });
      analytics.trackEvent('question_flagged', { kind: form.kind });
      onFlagged();
    } catch (error) {
      setErrors(error.fields ?? { form: error.message });
      setIsSending(false);
    }
  }

  return (
    <Dialog title={`Flag question ${question.number}`} onClose={onClose} isBusy={isSending}>
      <form className="dialog-form" onSubmit={submit}>
        <div className="dialog-body">
          <p className="hint">
            A maintainer of this exam reads your flag and answers it. You can follow the answer under My flags in your
            account menu.
          </p>
          <Field label="What is wrong?" isRequired error={errors.kind}>
            <div className="flag-kinds" role="radiogroup" aria-label="What is wrong?">
              {Object.entries(FLAG_KINDS).map(([id, kind]) => (
                <label key={id} className={`flag-kind ${form.kind === id ? 'is-selected' : ''}`}>
                  <input
                    type="radio"
                    name="kind"
                    value={id}
                    checked={form.kind === id}
                    disabled={openKinds.includes(id)}
                    onChange={() => change({ kind: id })}
                  />
                  <strong>{kind.label}</strong>
                  <span>{openKinds.includes(id) ? 'You already have an open flag of this kind.' : kind.hint}</span>
                </label>
              ))}
            </div>
          </Field>
          <Field
            label={form.kind === 'other' ? 'Describe the problem' : 'Why do you think so?'}
            isRequired
            error={errors.reason}
            hint={
              form.kind === 'other'
                ? 'Say what is wrong with the question and, if you can, how it should read.'
                : 'Say what is outdated or incorrect and what the right answer would be.'
            }
          >
            {control => (
              <>
                <textarea
                  {...control}
                  className="editor-textarea"
                  rows={5}
                  maxLength={MAX_TEXT}
                  value={form.reason}
                  onChange={event => change({ reason: event.target.value })}
                />
                <span className="hint">
                  {form.reason.trim().length} / {MAX_TEXT}
                </span>
              </>
            )}
          </Field>
          <Field
            label="Link with proof"
            error={errors.link}
            hint="Optional, but a link to Microsoft Learn or a release note makes it much easier to decide."
          >
            {control => (
              <input
                {...control}
                className="editor-input"
                type="url"
                inputMode="url"
                placeholder="https://learn.microsoft.com/..."
                value={form.link}
                onChange={event => change({ link: event.target.value })}
              />
            )}
          </Field>
          <FieldError message={errors.form ?? errors.detail} />
        </div>
        <div className="dialog-footer dialog-footer-end">
          <button type="button" className="button button-text" onClick={onClose} disabled={isSending}>
            Cancel
          </button>
          <button type="submit" className="button button-primary" disabled={isSending}>
            {isSending ? 'Sending…' : 'Send flag'}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
