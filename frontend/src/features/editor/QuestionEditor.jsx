import { useMemo, useState } from 'react';
import Breadcrumbs from '../../shared/ui/Breadcrumbs.jsx';
import Dialog from '../../shared/ui/Dialog.jsx';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import Status from '../../shared/ui/Status.jsx';
import ChoicesEditor from '../question-form/ChoicesEditor.jsx';
import DragDropEditor from '../question-form/DragDropEditor.jsx';
import DropdownEditor from '../question-form/DropdownEditor.jsx';
import DuplicateConfirm from './DuplicateConfirm.jsx';
import EditorFooter from './EditorFooter.jsx';
import EditorRail from './EditorRail.jsx';
import usePasteImage from '../question-form/assistant/usePasteImage.js';
import useQuestionHelper, { useNewSessionId } from '../question-form/assistant/useQuestionHelper.js';
import { sessionKeyFor } from '../question-form/assistant/helperHistory.js';
import { Field } from '../../shared/ui/FormBits.jsx';
import MarkdownField from '../../shared/ui/MarkdownField.jsx';
import OptionExamples from '../question-form/OptionExamples.jsx';
import PanelPicker from './PanelPicker.jsx';
import SectionCard from '../question-form/SectionCard.jsx';
import StatementsEditor from '../question-form/StatementsEditor.jsx';
import TypeSwitcher from '../question-form/TypeSwitcher.jsx';
import { draftToQuestion } from '../../domain/question/draftConvert.js';
import PreviousVersion from '../../domain/question/PreviousVersion.jsx';
import QuestionCheck from '../../domain/check/QuestionCheck.jsx';
import { EDITOR_HELP } from './editorHelp.js';
import { problemsIn } from '../question-form/editorProblems.js';
import useMediaQuery from '../../shared/hooks/useMediaQuery.js';
import useQuestionEditor from './useQuestionEditor.js';
import useSimilarQuestions from './useSimilarQuestions.js';
import { strongMatch } from '../../domain/question/similarity.js';

const TYPE_EDITORS = {
  multiple_choice: ChoicesEditor,
  dropdown: DropdownEditor,
  drag_drop: DragDropEditor,
  statements: StatementsEditor,
};

export default function QuestionEditor() {
  const editor = useQuestionEditor();
  const {
    providerSlug,
    examSlug,
    isEditing,
    exam,
    existing,
    draft,
    setDraft,
    update,
    errors,
    liveProblems,
    problems,
    areas,
  } = editor;
  const similar = useSimilarQuestions(examSlug, draft, existing.data?.number);
  const isWide = useMediaQuery('(min-width: 1100px)');
  const [railTab, setRailTab] = useState('preview');
  const [isSheetOpen, setIsSheetOpen] = useState(false);
  const [isDiscarding, setIsDiscarding] = useState(false);
  const freshSession = useNewSessionId();
  const helper = useQuestionHelper({
    examSlug,
    sessionKey: sessionKeyFor({ questionId: editor.questionId, newId: freshSession }),
    draft,
    setDraft,
  });
  const [duplicate, setDuplicate] = useState(null);
  const hasExplanation = draft.explanation.trim() !== '';
  const isReady = Boolean(exam.data) && (!isEditing || Boolean(existing.data?.can_edit));
  const question = useMemo(() => (exam.data ? draftToQuestion(draft, exam.data) : null), [draft, exam.data]);
  const TypeEditor = TYPE_EDITORS[draft.type];
  const countIn = section => problemsIn(problems, section).length;
  const isValidIn = section => problemsIn(liveProblems, section).length === 0;

  function requestSave(options = {}) {
    editor.save(options, () => {
      const match = strongMatch(similar);
      if (match) setDuplicate({ match, options });
      return !match;
    });
  }

  const showAssistant = () => {
    setRailTab('assistant');
    if (!isWide) setIsSheetOpen(true);
  };
  usePasteImage(file => {
    showAssistant();
    helper.send({ files: [file] });
  }, isReady);
  const isComparing = railTab === 'similar' && similar.results.length > 0;
  const rail = (
    <EditorRail
      similar={similar}
      question={question}
      examCode={exam.data?.code}
      tab={railTab}
      onTab={setRailTab}
      helper={helper}
    />
  );

  return (
    <div className="editor-page">
      <Breadcrumbs
        providerSlug={providerSlug}
        examSlug={examSlug}
        examCode={exam.data?.code}
        current={isEditing ? 'edit' : 'new'}
      />
      <div className="editor-title-row">
        <h1>{isEditing ? `Edit question${existing.data ? ` #${existing.data.number}` : ''}` : 'Add a question'}</h1>
        {editor.isDirty && (
          <span className="chip chip-warning" role="status">
            Unsaved changes
          </span>
        )}
      </div>
      <p className="editor-intro">
        {isEditing
          ? 'Saving sends this question back to review until a maintainer verifies it.'
          : 'New questions are marked unverified until a maintainer reviews them.'}
      </p>
      {existing.data && <QuestionCheck questionId={existing.data.id} />}
      {existing.data?.previous && (
        <PreviousVersion question={existing.data} onRestored={() => window.location.reload()} />
      )}
      <Status
        isLoading={(exam.isLoading && !exam.data) || (existing.isLoading && !existing.data)}
        error={exam.error ?? existing.error}
      />
      {existing.data && !existing.data.can_edit && (
        <p className="message-error">
          You can only edit your own unverified questions, or questions of exams you maintain.
        </p>
      )}
      {isReady && (
        <form
          className="editor-form"
          onSubmit={event => {
            event.preventDefault();
            requestSave();
          }}
          noValidate
        >
          <div className={`editor-grid ${isComparing ? 'is-comparing' : ''}`}>
            <div className="editor-main">
              {errors.form && (
                <p className="message message-error" role="alert">
                  {errors.form}
                </p>
              )}
              <SectionCard
                number={1}
                title="Question"
                help={EDITOR_HELP.question}
                problemCount={countIn(1)}
                isDone={isValidIn(1)}
              >
                <TypeSwitcher value={draft.type} onChange={type => update({ type })} />
                <Field
                  id="editor-area"
                  label="Area"
                  error={errors.area_id}
                  isRequired
                  hint={
                    areas.length
                      ? 'Which part of the exam does it belong to?'
                      : 'This exam has no areas yet. An admin has to add them first.'
                  }
                >
                  {control => (
                    <select
                      {...control}
                      value={draft.areaId}
                      onChange={event => update({ areaId: event.target.value })}
                      disabled={!areas.length}
                    >
                      <option value="">Choose…</option>
                      {areas.map(area => (
                        <option key={area.id} value={area.id}>
                          {area.name}
                        </option>
                      ))}
                    </select>
                  )}
                </Field>
                <MarkdownField
                  id="editor-stem"
                  label="Question text"
                  value={draft.stem}
                  onChange={stem => update({ stem })}
                  error={errors.stem}
                  rows={10}
                  isRequired
                  hasPreview={false}
                  placeholder="e.g. You have an Azure subscription that contains… You need to… What should you do?"
                  hint="Paste or drop screenshots straight into the text. Markdown is supported."
                />
              </SectionCard>
              <SectionCard
                number={2}
                title="Answers"
                help={EDITOR_HELP.answers[draft.type]}
                problemCount={countIn(2)}
                isDone={isValidIn(2)}
              >
                {TypeEditor && <TypeEditor draft={draft} update={update} errors={errors} />}
                {draft.type === 'answer_reveal' && (
                  <OptionExamples type="answer_reveal" ids={['text']} draft={draft} update={update} />
                )}
                {draft.type === 'answer_reveal' && (
                  <MarkdownField
                    id="editor-answer"
                    label="Answer"
                    value={draft.answerText}
                    onChange={answerText => update({ answerText })}
                    error={errors.answer_text}
                    rows={6}
                    isRequired
                    hasPreview={false}
                    hint="Describe the answer, or paste a screenshot with the correct selections marked."
                  />
                )}
              </SectionCard>
              <SectionCard
                number={3}
                title="Explanation"
                help={EDITOR_HELP.explanation}
                isOptional
                isDone={hasExplanation}
                problemCount={countIn(3)}
              >
                <MarkdownField
                  id="editor-explanation"
                  label="Why is this the answer?"
                  value={draft.explanation}
                  onChange={value => update({ explanation: value })}
                  error={errors.explanation}
                  rows={6}
                  hasPreview={false}
                  placeholder="Explain the reasoning and add links, e.g. [Azure docs](https://learn.microsoft.com/azure)."
                />
              </SectionCard>
              <SectionCard
                number={4}
                title="Attach case study or scenario"
                help={EDITOR_HELP.panel}
                isOptional={draft.panelMode === 'none'}
                isDone={draft.panelMode !== 'none' && isValidIn(4)}
                problemCount={countIn(4)}
              >
                <PanelPicker draft={draft} update={update} panels={exam.data.panels} errors={errors} />
              </SectionCard>
            </div>
            {isWide && (
              <aside className="editor-rail" aria-label="Similar questions and preview">
                {rail}
              </aside>
            )}
          </div>
          <EditorFooter
            problems={problems}
            isNarrow={!isWide}
            similar={similar}
            isSubmitting={editor.isSubmitting}
            isEditing={isEditing}
            canVerify={editor.canVerify && editor.isFromReview}
            canSave={areas.length > 0}
            isDirty={editor.isDirty}
            returnUrl={editor.returnUrl}
            onCancel={() => setIsDiscarding(true)}
            onSaveAndVerify={() => requestSave({ andVerify: true })}
            onOpenRail={tab => {
              setRailTab(tab);
              setIsSheetOpen(true);
            }}
          />
        </form>
      )}
      {isSheetOpen && !isWide && (
        <Dialog
          title="Preview, similar questions and assistant"
          className="is-sheet"
          onClose={() => setIsSheetOpen(false)}
        >
          <div className="dialog-body">{rail}</div>
        </Dialog>
      )}
      {isDiscarding && (
        <ConfirmDialog
          title="Discard your changes?"
          message="Your edits to this question will be lost."
          confirmLabel="Discard"
          onConfirm={editor.leave}
          onClose={() => setIsDiscarding(false)}
        />
      )}
      {duplicate && (
        <DuplicateConfirm
          match={duplicate.match}
          examCode={exam.data?.code}
          onSave={() => editor.save(duplicate.options)}
          onClose={() => setDuplicate(null)}
        />
      )}
    </div>
  );
}
