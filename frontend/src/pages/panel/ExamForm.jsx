import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../api.js';
import { AddButton, Field, FieldError, RemoveButton } from '../../components/editor/FormBits.jsx';
import MarkdownField from '../../components/editor/MarkdownField.jsx';
import useFetch from '../../hooks/useFetch.js';
import { removeAt, replaceAt } from '../../questionDraft.js';

const EMPTY_EXAM = { provider: '', code: '', title: '', official_url: '', description: '', areas: [''] };

function move(list, index, offset) {
  const target = index + offset;
  if (target < 0 || target >= list.length) return list;
  const next = [...list];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}

export default function ExamForm({ providersVersion, onCreated }) {
  const providers = useFetch(api.providers, [providersVersion]);
  const [exam, setExam] = useState(EMPTY_EXAM);
  const [errors, setErrors] = useState({});
  const [created, setCreated] = useState(null);
  const [isSaving, setIsSaving] = useState(false);
  const update = patch => setExam(current => ({ ...current, ...patch }));

  async function handleSubmit(event) {
    event.preventDefault();
    setIsSaving(true);
    try {
      const saved = await api.createExam({ ...exam, areas: exam.areas.filter(area => area.trim()) });
      setCreated(saved);
      onCreated();
      setExam(EMPTY_EXAM);
      setErrors({});
    } catch (saveError) {
      setErrors(saveError.fields ?? { form: saveError.message });
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <fieldset className="editor-section">
        <legend>new exam</legend>
        {created && (
          <p className="notice">
            Created {created.code}: <Link to={`/${created.provider}/${created.slug}`}>open exam</Link> · <Link to={`/${created.provider}/${created.slug}/new`}>add questions</Link>
          </p>
        )}
        <Field label="provider" error={errors.provider} isRequired>
          <select value={exam.provider} onChange={event => update({ provider: event.target.value })} aria-label="Exam provider">
            <option value="">Choose…</option>
            {providers.data?.map(provider => <option key={provider.slug} value={provider.slug}>{provider.name}</option>)}
          </select>
        </Field>
        <div className="panel-row">
          <Field label="code" error={errors.code} isRequired>
            <input className="editor-input" value={exam.code} onChange={event => update({ code: event.target.value })} aria-label="Exam code" placeholder="TA-004" />
          </Field>
          <Field label="title" error={errors.title} isRequired>
            <input className="editor-input" value={exam.title} onChange={event => update({ title: event.target.value })} aria-label="Exam title" placeholder="Terraform Associate" />
          </Field>
        </div>
        <Field label="official exam page" error={errors.official_url}>
          <input className="editor-input" value={exam.official_url} onChange={event => update({ official_url: event.target.value })} aria-label="Official exam page" placeholder="https://…" />
        </Field>
        <MarkdownField label="description" value={exam.description} onChange={description => update({ description })} error={errors.description} rows={4} />
        <Field label="areas" hint="The sections of the exam. Every question belongs to one." error={errors.areas} isRequired>
          {exam.areas.map((area, index) => (
            <div key={index} className="editor-row">
              <input className="editor-input" value={area} onChange={event => update({ areas: replaceAt(exam.areas, index, event.target.value) })} aria-label={`Area ${index + 1}`} placeholder={`Area ${index + 1}`} />
              <button type="button" className="row-remove" onClick={() => update({ areas: move(exam.areas, index, -1) })} disabled={index === 0} aria-label="Move up">↑</button>
              <button type="button" className="row-remove" onClick={() => update({ areas: move(exam.areas, index, 1) })} disabled={index === exam.areas.length - 1} aria-label="Move down">↓</button>
              <RemoveButton label="Remove area" onClick={() => update({ areas: removeAt(exam.areas, index) })} isDisabled={exam.areas.length <= 1} />
            </div>
          ))}
          <AddButton onClick={() => update({ areas: [...exam.areas, ''] })}>area</AddButton>
        </Field>
        <FieldError message={errors.form} />
        <div className="editor-submit">
          <button type="submit" className="button button-primary" disabled={isSaving}>{isSaving ? 'creating…' : 'create exam'}</button>
        </div>
      </fieldset>
    </form>
  );
}
