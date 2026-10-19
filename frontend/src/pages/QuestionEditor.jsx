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
import TypeExample from '../components/editor/TypeExample.jsx';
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
      <h1 className="page-title">{isEditing ? `Edit question${existing.data ? ` #${existing.data.number}` : ''}` : 'Add a question'}</h1>
      <p className="editor-intro">
        {isEditing ? 'Saving sends this question back to review until a maintainer verifies it.' : 'New questions are marked unverified until a maintainer reviews them.'}
      </p>
      <Status isLoading={(exam.isLoading && !exam.data) || (existing.isLoading && !existing.data)} error={exam.error ?? existing.error} />
      {existing.data && !existing.data.can_edit && <p className="message-error">You can only edit your own unverified questions, or questions of exams you maintain.</p>}
      {exam.data && (!isEditing || existing.data?.can_edit) && (
        <form className="editor-form" onSubmit={event => { event.preventDefault(); save(); }} noValidate>
          <fieldset className="editor-section">
            <legend>1. What kind of question?</legend>
            <TypePicker value={draft.type} onChange={type => update({ type })} />
            {draft.type === 'answer_reveal' && (
              <p className="note" role="note">
                <strong>Check whether another type fits better.</strong> Hotspot questions are not graded: users only reveal the answer and mark themselves right or wrong. If the answer can be written as choices, dropdowns, yes/no statements or drag &amp; drop targets, pick one of those instead; they are checked automatically and count in progress and exams. Use Hotspot only for exhibits that cannot be turned into one of them.
              </p>
            )}
            <Field label="Area" error={errors.area_id} isRequired hint={areas.length ? 'Which part of the exam does it belong to?' : 'This exam has no areas yet. An admin has to add them first.'}>
              <select className="editor-select-large" value={draft.areaId} onChange={event => update({ areaId: event.target.value })} aria-label="Area" disabled={!areas.length}>
                <option value="">Choose…</option>
                {areas.map(area => <option key={area.id} value={area.id}>{area.name}</option>)}
              </select>
            </Field>
          </fieldset>
          <TypeExample type={draft.type} />
          <fieldset className="editor-section">
            <legend>2. The question</legend>
            <MarkdownField label="Question text" value={draft.stem} onChange={stem => update({ stem })} error={errors.stem} rows={8} isRequired
              placeholder="e.g. You have an Azure subscription that contains… You need to… What should you do?"
              hint="Paste or drop screenshots straight into the text. Markdown is supported." />
          </fieldset>
          {TypeEditor && <TypeEditor draft={draft} update={update} errors={errors} />}
          {draft.type === 'answer_reveal' && (
            <fieldset className="editor-section">
              <legend>Answer</legend>
              <MarkdownField label="Answer" value={draft.answerText} onChange={answerText => update({ answerText })} error={errors.answer_text} rows={6} isRequired
                hint="Describe the answer, or paste a screenshot with the correct selections marked." />
            </fieldset>
          )}
          <fieldset className="editor-section">
            <legend>Explanation <span className="optional">optional</span></legend>
            <MarkdownField label="Why is this the answer?" value={draft.explanation} onChange={explanation => update({ explanation })} error={errors.explanation} rows={6}
              placeholder="Explain the reasoning and add links, e.g. [Azure docs](https://learn.microsoft.com/azure)." />
          </fieldset>
          <details className="editor-optional" open={draft.panelMode !== 'none'}>
            <summary>Attach a case study or scenario <span className="optional">optional</span></summary>
            <PanelPicker draft={draft} update={update} panels={exam.data.panels} errors={errors} />
          </details>
          <div className="editor-actions">
            {errorCount > 0 && (
              <button type="button" className="error-count" onClick={scrollToFirstError}>
                {errors.form ?? `${errorCount} ${errorCount === 1 ? 'problem' : 'problems'} to fix`}
              </button>
            )}
            <button type="button" className="button button-text" onClick={() => setIsPreviewOpen(!isPreviewOpen)}>{isPreviewOpen ? 'Hide preview' : 'Preview question'}</button>
            <span className="editor-actions-end">
              <Link to={returnUrl} className="button button-text">Cancel</Link>
              {canVerify && isFromReview && (
                <button type="button" className="button button-text" onClick={() => save({ andVerify: true })} disabled={isSubmitting}>Save &amp; verify</button>
              )}
              <button type="submit" className="button button-primary" disabled={isSubmitting || !areas.length}>
                {isSubmitting ? 'Saving…' : isEditing ? 'Save' : 'Submit for review'}
              </button>
            </span>
          </div>
        </form>
      )}
      {isPreviewOpen && exam.data && <PreviewDrawer question={draftToQuestion(draft, exam.data)} onClose={() => setIsPreviewOpen(false)} />}
    </div>
  );
}
