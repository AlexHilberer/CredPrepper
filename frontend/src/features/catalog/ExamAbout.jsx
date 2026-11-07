import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { Field } from '../../shared/ui/FormBits.jsx';
import MarkdownField from '../../shared/ui/MarkdownField.jsx';
import RichText from '../../shared/ui/RichText.jsx';
import Icon from '../../shared/ui/Icon.jsx';

export default function ExamAbout({ exam, onSaved }) {
  const [form, setForm] = useState(null);
  const [errors, setErrors] = useState({});
  const [isSaving, setIsSaving] = useState(false);

  async function save() {
    setIsSaving(true);
    try {
      await api.updateExam(exam.slug, form);
      setForm(null);
      setErrors({});
      onSaved();
    } catch (saveError) {
      setErrors(saveError.fields ?? { description: saveError.message });
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <section className="exam-panel">
      <div className="panel-heading">
        <h2 className="panel-title">About{exam.level && <span className="chip about-level">{exam.level}</span>}</h2>
        {exam.can_maintain && !form && (
          <button
            type="button"
            className="card-action"
            onClick={() => setForm({ description: exam.description ?? '', official_url: exam.official_url ?? '' })}
          >
            <Icon name="edit" />
            Edit
          </button>
        )}
      </div>
      {form ? (
        <div className="editor-form">
          <MarkdownField
            label="Description"
            value={form.description}
            onChange={description => setForm({ ...form, description })}
            error={errors.description}
            rows={8}
          />
          <Field label="Official exam page" error={errors.official_url}>
            {control => (
              <input
                {...control}
                className="editor-input"
                value={form.official_url ?? ''}
                onChange={event => setForm({ ...form, official_url: event.target.value })}
                placeholder="https://…"
              />
            )}
          </Field>
          <div className="editor-submit">
            <button type="button" className="button button-primary" onClick={save} disabled={isSaving}>
              {isSaving ? 'Saving…' : 'Save'}
            </button>
            <button
              type="button"
              className="button button-text"
              onClick={() => {
                setForm(null);
                setErrors({});
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      ) : exam.description ? (
        <RichText markdown={exam.description} />
      ) : (
        <p className="message">No description yet.{exam.can_maintain ? ' Use edit to add one.' : ''}</p>
      )}
    </section>
  );
}
