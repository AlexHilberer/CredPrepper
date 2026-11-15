import ChoicesEditor from './ChoicesEditor.jsx';
import DragDropEditor from './DragDropEditor.jsx';
import DropdownEditor from './DropdownEditor.jsx';
import OptionExamples from './OptionExamples.jsx';
import SectionCard from './SectionCard.jsx';
import StatementsEditor from './StatementsEditor.jsx';
import TypeSwitcher from './TypeSwitcher.jsx';
import HelperPanel from './assistant/HelperPanel.jsx';
import { problemsIn } from './editorProblems.js';
import { EDITOR_HELP } from './editorHelp.js';
import { Field } from '../../shared/ui/FormBits.jsx';
import MarkdownField from '../../shared/ui/MarkdownField.jsx';

const TYPE_EDITORS = {
  multiple_choice: ChoicesEditor,
  dropdown: DropdownEditor,
  drag_drop: DragDropEditor,
  statements: StatementsEditor,
};

/** A numbered card in the page form; the compact form (a dialog) shows its content without the card. */
function Section({ isCompact, children, ...card }) {
  return isCompact ? children : <SectionCard {...card}>{children}</SectionCard>;
}

/**
 * The question part of the editor and of the import review's dialog: type, area, text, answers and explanation.
 * `children` come after the explanation (the page adds its case study picker there); `helper` shows the assistant
 * inline in the compact form, and `isAssistantUnavailable` explains why it cannot yet.
 */
export default function QuestionForm({
  draft,
  update,
  errors,
  areas,
  problems = [],
  liveProblems = [],
  isCompact = false,
  helper = null,
  isAssistantUnavailable = false,
  children,
}) {
  const TypeEditor = TYPE_EDITORS[draft.type];
  const countIn = section => problemsIn(problems, section).length;
  const isValidIn = section => problemsIn(liveProblems, section).length === 0;
  const isReveal = draft.type === 'answer_reveal';
  return (
    <>
      <Section
        isCompact={isCompact}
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
          rows={isCompact ? 6 : 10}
          isRequired
          hasPreview={isCompact}
          placeholder={
            isCompact
              ? undefined
              : 'e.g. You have an Azure subscription that contains… You need to… What should you do?'
          }
          hint={isCompact ? undefined : 'Paste or drop screenshots straight into the text. Markdown is supported.'}
        />
      </Section>
      <Section
        isCompact={isCompact}
        number={2}
        title="Answers"
        help={EDITOR_HELP.answers[draft.type]}
        problemCount={countIn(2)}
        isDone={isValidIn(2)}
      >
        {TypeEditor && <TypeEditor draft={draft} update={update} errors={errors} />}
        {isReveal && <OptionExamples type="answer_reveal" ids={['text']} draft={draft} update={update} />}
        {isReveal && (
          <MarkdownField
            id="editor-answer"
            label="Answer"
            value={draft.answerText}
            onChange={answerText => update({ answerText })}
            error={errors.answer_text}
            rows={isCompact ? 5 : 6}
            isRequired
            hasPreview={isCompact}
            hint={
              isCompact ? undefined : 'Describe the answer, or paste a screenshot with the correct selections marked.'
            }
          />
        )}
      </Section>
      <Section
        isCompact={isCompact}
        number={3}
        title="Explanation"
        help={EDITOR_HELP.explanation}
        isOptional
        isDone={draft.explanation.trim() !== ''}
        problemCount={countIn(3)}
      >
        <MarkdownField
          id="editor-explanation"
          label={isCompact ? 'Explanation' : 'Why is this the answer?'}
          value={draft.explanation}
          onChange={value => update({ explanation: value })}
          error={errors.explanation}
          rows={isCompact ? 4 : 6}
          hasPreview={isCompact}
          placeholder={
            isCompact
              ? undefined
              : 'Explain the reasoning and add links, e.g. [Azure docs](https://learn.microsoft.com/azure).'
          }
        />
      </Section>
      {children}
      {isCompact && (helper || isAssistantUnavailable) && (
        <details className="helper-section" open>
          <summary>Assistant</summary>
          {helper ? (
            <HelperPanel helper={helper} />
          ) : (
            <p className="hint">The assistant needs the areas of the exam; they are set when the file has been read.</p>
          )}
        </details>
      )}
    </>
  );
}
