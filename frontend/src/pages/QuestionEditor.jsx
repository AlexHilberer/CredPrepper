import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { api } from '../api.js';
import ChoicesEditor from '../components/editor/ChoicesEditor.jsx';
import DragDropEditor from '../components/editor/DragDropEditor.jsx';
import DropdownEditor from '../components/editor/DropdownEditor.jsx';
import { Field } from '../components/editor/FormBits.jsx';
import MarkdownField from '../components/editor/MarkdownField.jsx';
import PanelPicker from '../components/editor/PanelPicker.jsx';
import PreviewDrawer from '../components/editor/PreviewDrawer.jsx';
import StatementsEditor from '../components/editor/StatementsEditor.jsx';
import TypePicker from '../components/editor/TypePicker.jsx';
import Status from '../components/Status.jsx';
import useFetch from '../hooks/useFetch.js';
import { draftToQuestion, draftToSubmission, emptyDraft, questionToDraft, validateDraft } from '../questionDraft.js';

const TYPE_EDITORS = { multiple_choice: ChoicesEditor, dropdown: DropdownEditor, drag_drop: DragDropEditor, statements: StatementsEditor };

function scrollToFirstError() {
  requestAnimationFrame(() => document.querySelector('.editor-form .field-error')?.scrollIntoView({ behavior: 'smooth', block: 'center' }));
}

export default function QuestionEditor() {
  const { providerSlug, examSlug, questionId } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const isFromReview = useSearchParams()[0].get('review') === '1';
  const exam = useFetch(() => api.exam(examSlug), [examSlug]);
  const existing = useFetch(() => (questionId ? api.question(questionId) : Promise.resolve(null)), [questionId]);
  const [draft, setDraft] = useState(emptyDraft);
  const [errors, setErrors] = useState({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isPreviewOpen, setIsPreviewOpen] = useState(false);
  const [hasTriedSaving, setHasTriedSaving] = useState(false);
  const update = patch => setDraft(current => ({ ...current, ...patch }));
  const landingUrl = `/${providerSlug}/${examSlug}`;
  const isEditing = Boolean(questionId);
  const returnUrl = location.state?.from ?? (isFromReview ? '/review' : isEditing ? `${landingUrl}/questions` : landingUrl);
  const canVerify = isEditing && existing.data?.can_verify;
  const TypeEditor = TYPE_EDITORS[draft.type];
  const areas = exam.data?.areas.filter(area => area.id !== 'none') ?? [];
  const errorCount = Object.keys(errors).length;

  useEffect(() => {
    if (existing.data) setDraft(questionToDraft(existing.data));
  }, [existing.data]);

  useEffect(() => {
    if (hasTriedSaving) setErrors(validateDraft(draft));
  }, [draft, hasTriedSaving]);

  async function save({ andVerify = false } = {}) {
    const draftErrors = validateDraft(draft);
    setHasTriedSaving(true);
    setErrors(draftErrors);
    if (Object.keys(draftErrors).length) {
      scrollToFirstError();
      return;
    }
    setIsSubmitting(true);
    try {
      if (!isEditing) {
        const question = await api.submitQuestion(examSlug, draftToSubmission(draft));
        navigate(landingUrl, { state: { notice: `Question #${question.number} submitted. It stays unverified until a maintainer reviews it.` } });
        return;
      }
      const question = await api.updateQuestion(questionId, draftToSubmission(draft));
      if (andVerify) await api.verifyQuestion(questionId);
      const outcome = andVerify ? 'saved and verified' : 'saved; it is back in review';
      navigate(returnUrl, { state: { notice: `Question #${question.number} ${outcome}.` } });
    } catch (submitError) {
      setErrors(submitError.fields ?? { form: submitError.message });
      setIsSubmitting(false);
      scrollToFirstError();
    }
  }

  return (
    <div className={`editor-page ${isPreviewOpen ? 'has-preview' : ''}`}>
      <nav className="breadcrumbs">
        <Link to="/">Providers</Link> / <Link to={`/${providerSlug}`} className="capitalize">{providerSlug}</Link> / <Link to={landingUrl}>{exam.data?.code ?? examSlug}</Link> / {isEditing ? 'edit' : 'new'}
      </nav>
      <h1>{isEditing ? `edit question${existing.data ? ` #${existing.data.number}` : ''}` : 'add a question'}</h1>
      <p className="editor-intro">
        {isEditing ? 'Saving sends this question back to review until a maintainer verifies it.' : 'New questions are marked unverified until a maintainer reviews them.'}
      </p>
      <Status isLoading={(exam.isLoading && !exam.data) || (existing.isLoading && !existing.data)} error={exam.error ?? existing.error} />
      {existing.data && !existing.data.can_edit && <p className="message-error">You can only edit your own unverified questions, or questions of exams you maintain.</p>}
      {exam.data && (!isEditing || existing.data?.can_edit) && (
        <form className="editor-form" onSubmit={event => { event.preventDefault(); save(); }} noValidate>
          <fieldset className="editor-section">
            <legend>1. what kind of question?</legend>
            <TypePicker value={draft.type} onChange={type => update({ type })} />
            <Field label="area" error={errors.area_id} isRequired hint={areas.length ? 'Which part of the exam does it belong to?' : 'This exam has no areas yet. An admin has to add them first.'}>
              <select className="editor-select-large" value={draft.areaId} onChange={event => update({ areaId: event.target.value })} aria-label="Area" disabled={!areas.length}>
                <option value="">Choose…</option>
                {areas.map(area => <option key={area.id} value={area.id}>{area.name}</option>)}
              </select>
            </Field>
          </fieldset>
          <fieldset className="editor-section">
            <legend>2. the question</legend>
            <MarkdownField label="question text" value={draft.stem} onChange={stem => update({ stem })} error={errors.stem} rows={8} isRequired
              placeholder="e.g. You have an Azure subscription that contains… You need to… What should you do?"
              hint="Paste or drop screenshots straight into the text. Markdown is supported." />
          </fieldset>
          {TypeEditor && <TypeEditor draft={draft} update={update} errors={errors} />}
          {draft.type === 'answer_reveal' && (
            <fieldset className="editor-section">
              <legend>answer</legend>
              <MarkdownField label="answer" value={draft.answerText} onChange={answerText => update({ answerText })} error={errors.answer_text} rows={6} isRequired
                hint="Describe the answer, or paste a screenshot with the correct selections marked." />
            </fieldset>
          )}
          <fieldset className="editor-section">
            <legend>explanation <span className="optional">optional</span></legend>
            <MarkdownField label="why is this the answer?" value={draft.explanation} onChange={explanation => update({ explanation })} error={errors.explanation} rows={6}
              placeholder="Explain the reasoning and add links, e.g. [Azure docs](https://learn.microsoft.com/azure)." />
          </fieldset>
          <details className="editor-optional" open={draft.panelMode !== 'none'}>
            <summary>attach a case study or scenario <span className="optional">optional</span></summary>
            <PanelPicker draft={draft} update={update} panels={exam.data.panels} errors={errors} />
          </details>
          <div className="editor-actions">
            {errorCount > 0 && (
              <button type="button" className="error-count" onClick={scrollToFirstError}>
                {errors.form ?? `${errorCount} ${errorCount === 1 ? 'problem' : 'problems'} to fix`}
              </button>
            )}
            <button type="button" className="button button-text" onClick={() => setIsPreviewOpen(!isPreviewOpen)}>{isPreviewOpen ? 'hide preview' : 'preview question'}</button>
            <span className="editor-actions-end">
              <Link to={returnUrl} className="button button-text">cancel</Link>
              {canVerify && isFromReview && (
                <button type="button" className="button button-text" onClick={() => save({ andVerify: true })} disabled={isSubmitting}>save &amp; verify</button>
              )}
              <button type="submit" className="button button-primary" disabled={isSubmitting || !areas.length}>
                {isSubmitting ? 'saving…' : isEditing ? 'save' : 'submit for review'}
              </button>
            </span>
          </div>
        </form>
      )}
      {isPreviewOpen && exam.data && <PreviewDrawer question={draftToQuestion(draft, exam.data)} onClose={() => setIsPreviewOpen(false)} />}
    </div>
  );
}
