import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { api } from '../api.js';
import ChoicesEditor from '../components/editor/ChoicesEditor.jsx';
import DragDropEditor from '../components/editor/DragDropEditor.jsx';
import DropdownEditor from '../components/editor/DropdownEditor.jsx';
import { Field } from '../components/editor/FormBits.jsx';
import MarkdownField from '../components/editor/MarkdownField.jsx';
import PanelPicker from '../components/editor/PanelPicker.jsx';
import StatementsEditor from '../components/editor/StatementsEditor.jsx';
import QuestionCard from '../components/QuestionCard.jsx';
import Status from '../components/Status.jsx';
import useFetch from '../hooks/useFetch.js';
import { draftToQuestion, draftToSubmission, emptyDraft, questionToDraft, validateDraft } from '../questionDraft.js';
import { TYPE_LABELS } from '../questionTypes.js';

const TYPE_EDITORS = { multiple_choice: ChoicesEditor, dropdown: DropdownEditor, drag_drop: DragDropEditor, statements: StatementsEditor };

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
  const [isShowingAnswers, setIsShowingAnswers] = useState(true);
  const update = patch => setDraft(current => ({ ...current, ...patch }));
  const landingUrl = `/${providerSlug}/${examSlug}`;
  const isEditing = Boolean(questionId);
  const returnUrl = location.state?.from ?? (isFromReview ? '/review' : isEditing ? `${landingUrl}/questions` : landingUrl);
  const canVerify = isEditing && existing.data?.can_verify;

  useEffect(() => {
    if (existing.data) setDraft(questionToDraft(existing.data));
  }, [existing.data]);
  const TypeEditor = TYPE_EDITORS[draft.type];
  const areas = exam.data?.areas.filter(area => area.id !== 'none') ?? [];
  const errorCount = Object.keys(errors).length;

  async function save({ andVerify = false } = {}) {
    const draftErrors = validateDraft(draft);
    setErrors(draftErrors);
    if (Object.keys(draftErrors).length) return;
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
    }
  }

  return (
    <>
      <nav className="breadcrumbs">
        <Link to="/">Providers</Link> / <Link to={`/${providerSlug}`} className="capitalize">{providerSlug}</Link> / <Link to={landingUrl}>{exam.data?.code ?? examSlug}</Link> / new
      </nav>
      <h1>{isEditing ? `edit question${existing.data ? ` #${existing.data.number}` : ''}` : 'add a question'}</h1>
      <p className="editor-intro">
        {isEditing ? 'Saving sends this question back to review until a maintainer verifies it.' : 'New questions are marked unverified until a maintainer reviews them.'}
      </p>
      <Status isLoading={(exam.isLoading && !exam.data) || (existing.isLoading && !existing.data)} error={exam.error ?? existing.error} />
      {existing.data && !existing.data.can_edit && <p className="message-error">You can only edit your own unverified questions, or questions of exams you maintain.</p>}
      {exam.data && (!isEditing || existing.data?.can_edit) && (
        <div className="editor-layout">
          <form className="editor-form" onSubmit={event => { event.preventDefault(); save(); }} noValidate>
            <fieldset className="editor-section">
              <legend>basics</legend>
              <Field label="type" isRequired>
                <select value={draft.type} onChange={event => update({ type: event.target.value })} aria-label="Question type">
                  {Object.entries(TYPE_LABELS).map(([type, label]) => <option key={type} value={type}>{label}</option>)}
                </select>
              </Field>
              <Field label="area" error={errors.area_id} isRequired hint={areas.length ? null : 'This exam has no areas yet. An admin has to add them first.'}>
                <select value={draft.areaId} onChange={event => update({ areaId: event.target.value })} aria-label="Area" disabled={!areas.length}>
                  <option value="">Choose…</option>
                  {areas.map(area => <option key={area.id} value={area.id}>{area.name}</option>)}
                </select>
              </Field>
            </fieldset>
            <PanelPicker draft={draft} update={update} panels={exam.data.panels} errors={errors} />
            <fieldset className="editor-section">
              <legend>question</legend>
              <MarkdownField label="question text" value={draft.stem} onChange={stem => update({ stem })} error={errors.stem} rows={6} isRequired
                hint="Markdown is supported. Use + image for screenshots and exhibits." />
            </fieldset>
            {TypeEditor && <TypeEditor draft={draft} update={update} errors={errors} />}
            {draft.type === 'answer_reveal' && (
              <fieldset className="editor-section">
                <legend>answer</legend>
                <MarkdownField label="answer" value={draft.answerText} onChange={answerText => update({ answerText })} error={errors.answer_text} isRequired
                  hint="Describe the answer, or upload a screenshot with the correct selections marked." />
              </fieldset>
            )}
            <fieldset className="editor-section">
              <legend>explanation</legend>
              <MarkdownField label="reasoning" value={draft.explanation} onChange={explanation => update({ explanation })} error={errors.explanation}
                hint="Optional. Explain why the answer is right; add links like [docs](https://learn.microsoft.com)." />
            </fieldset>
            <div className="editor-submit">
              {errorCount > 0 && (
                <div className="message-error" role="alert">
                  {errors.form ?? `Fix ${errorCount === 1 ? 'the problem' : `${errorCount} problems`} above:`}
                  {!errors.form && <ul>{Object.entries(errors).map(([path, message]) => <li key={path}>{message}</li>)}</ul>}
                </div>
              )}
              <button type="submit" className="button button-primary" disabled={isSubmitting || !areas.length}>
                {isSubmitting ? 'saving…' : isEditing ? 'save' : 'submit for review'}
              </button>
              {canVerify && isFromReview && (
                <button type="button" className="button button-text" onClick={() => save({ andVerify: true })} disabled={isSubmitting}>save &amp; verify</button>
              )}
              <Link to={returnUrl} className="button button-text">cancel</Link>
            </div>
          </form>
          <aside className="editor-preview">
            <div className="editor-preview-header">
              <h2 className="panel-title">preview</h2>
              <label className="switch">
                <input type="checkbox" checked={isShowingAnswers} onChange={event => setIsShowingAnswers(event.target.checked)} />
                <span className="switch-track" aria-hidden="true" />
                show answers
              </label>
            </div>
            <QuestionCard key={`${draft.type}-${isShowingAnswers}`} question={draftToQuestion(draft, exam.data)} isRevealedByDefault={isShowingAnswers} />
          </aside>
        </div>
      )}
    </>
  );
}
