import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { draftToSubmission, questionToDraft } from '../../domain/question/draftConvert.js';
import { validateDraft } from '../question-form/draftValidate.js';
import useAction from '../../shared/hooks/useAction.js';
import { candidateQuestion } from './importStatus.js';
import Dialog from '../../shared/ui/Dialog.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import ChoicesEditor from '../question-form/ChoicesEditor.jsx';
import DragDropEditor from '../question-form/DragDropEditor.jsx';
import DropdownEditor from '../question-form/DropdownEditor.jsx';
import { Field } from '../../shared/ui/FormBits.jsx';
import MarkdownField from '../../shared/ui/MarkdownField.jsx';
import StatementsEditor from '../question-form/StatementsEditor.jsx';
import TypeSwitcher from '../question-form/TypeSwitcher.jsx';
import Icon from '../../shared/ui/Icon.jsx';
import HelperPanel from '../question-form/assistant/HelperPanel.jsx';
import usePasteImage from '../question-form/assistant/usePasteImage.js';
import useQuestionHelper from '../question-form/assistant/useQuestionHelper.js';
import { sessionKeyFor } from '../question-form/assistant/helperHistory.js';

const TYPE_EDITORS = {
  multiple_choice: ChoicesEditor,
  dropdown: DropdownEditor,
  drag_drop: DragDropEditor,
  statements: StatementsEditor,
};

/** Fixes one candidate with the editor's own form parts; the case study or scenario it came with stays as it was. */
export default function CandidateEditDialog({ job, item, areas, onSaved, onClose }) {
  const [draft, setDraft] = useState(() =>
    questionToDraft({ ...candidateQuestion(item), area_id: item.draft.area_id || null, panel: null }),
  );
  const [errors, setErrors] = useState({});
  const update = patch => setDraft(current => ({ ...current, ...patch }));
  const TypeEditor = TYPE_EDITORS[draft.type];
  const save = useAction({ label: 'Saving the question', success: 'Question saved.' }, async () => {
    const found = validateDraft(draft);
    setErrors(found);
    if (Object.keys(found).length) return;
    await api.editImportItem(job.id, item.index, {
      ...draftToSubmission(draft),
      panel_id: null,
      new_panel: item.draft.new_panel ?? null,
    });
    onSaved();
    onClose();
  });

  const discard = useAction(
    { label: 'Discarding the question', success: 'Question discarded. Restore it from the Discarded tab.' },
    async () => {
      await api.decideImportItem(job.id, item.index, 'discarded');
      onSaved();
      onClose();
    },
  );
  const busy = save.isBusy || discard.isBusy;
  // an import that creates a new exam has no exam yet: its area names go with each message
  const newAreas = job.exam ? [] : (job.new_exam?.areas ?? []);
  const hasAssistant = Boolean(job.exam) || newAreas.length > 0;
  const helper = useQuestionHelper({
    examSlug: job.exam ?? '',
    sessionKey: sessionKeyFor({ importJobId: job.id, importIndex: item.index }),
    draft,
    setDraft,
    context: job.exam ? {} : { areas: newAreas, exam_label: job.new_exam?.code ?? '' },
  });
  usePasteImage(file => helper.send({ files: [file] }), hasAssistant);

  return (
    <Dialog title={`Edit question ${item.index + 1}`} className="is-wide" onClose={onClose} isBusy={busy}>
      <form
        onSubmit={event => {
          event.preventDefault();
          save.run();
        }}
        noValidate
      >
        <div className="dialog-body">
          <TypeSwitcher value={draft.type} onChange={type => update({ type })} />
          <MarkdownField
            id="candidate-stem"
            label="Question text"
            value={draft.stem}
            onChange={stem => update({ stem })}
            error={errors.stem}
            rows={6}
            isRequired
          />
          <Field id="candidate-area" label="Area" error={errors.area_id} isRequired>
            {control => (
              <select {...control} value={draft.areaId} onChange={event => update({ areaId: event.target.value })}>
                <option value="">Choose…</option>
                {areas.map(area => (
                  <option key={area.id} value={area.id}>
                    {area.name}
                  </option>
                ))}
              </select>
            )}
          </Field>
          {TypeEditor && <TypeEditor draft={draft} update={update} errors={errors} />}
          {draft.type === 'answer_reveal' && (
            <MarkdownField
              id="candidate-answer"
              label="Answer"
              value={draft.answerText}
              onChange={answerText => update({ answerText })}
              error={errors.answer_text}
              rows={5}
              isRequired
            />
          )}
          <MarkdownField
            id="candidate-explanation"
            label="Explanation"
            value={draft.explanation}
            onChange={explanation => update({ explanation })}
            error={errors.explanation}
            rows={4}
          />
          <details className="helper-section" open>
            <summary>Assistant</summary>
            {hasAssistant ? (
              <HelperPanel helper={helper} />
            ) : (
              <p className="hint">
                The assistant needs the areas of the exam; they are set when the file has been read.
              </p>
            )}
          </details>
          <ErrorNote error={save.error ?? discard.error} />
        </div>
        <footer className="dialog-footer dialog-footer-end">
          <button
            type="button"
            className="button button-danger"
            onClick={discard.run}
            disabled={busy}
            title="Leave this question out of the import; you can restore it later"
          >
            <Icon name="close" />
            {discard.isBusy ? 'Discarding…' : 'Discard question'}
          </button>
          <span className="spacer" />
          <button type="button" className="button button-text" onClick={onClose} disabled={busy}>
            Cancel
          </button>
          <button type="submit" className="button button-primary" disabled={busy}>
            {save.isBusy ? 'Saving…' : 'Save changes'}
          </button>
        </footer>
      </form>
    </Dialog>
  );
}
