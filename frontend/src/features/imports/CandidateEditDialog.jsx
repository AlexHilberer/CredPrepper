import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { validateDraft } from '../question-form/draftValidate.js';
import useAction from '../../shared/hooks/useAction.js';
import { candidateDraft, candidateSubmission } from './importStatus.js';
import FormDialog from '../../shared/ui/FormDialog.jsx';
import QuestionForm from '../question-form/QuestionForm.jsx';
import useDraftHelper from '../question-form/useDraftHelper.js';
import Icon from '../../shared/ui/Icon.jsx';
import { sessionKeyFor } from '../question-form/assistant/helperHistory.js';

/** Fixes one candidate with the editor's own form parts; the case study or scenario it came with stays as it was. */
export default function CandidateEditDialog({ job, item, areas, onSaved, onClose }) {
  const [draft, setDraft] = useState(() => candidateDraft(item));
  const [errors, setErrors] = useState({});
  const update = patch => setDraft(current => ({ ...current, ...patch }));
  const save = useAction({ label: 'Saving the question', success: 'Question saved.' }, async () => {
    const found = validateDraft(draft);
    setErrors(found);
    if (Object.keys(found).length) return;
    await api.editImportItem(job.id, item.index, candidateSubmission(item, draft));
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
  const helper = useDraftHelper({
    examSlug: job.exam ?? '',
    sessionKey: sessionKeyFor({ importJobId: job.id, importIndex: item.index }),
    draft,
    setDraft,
    context: job.exam ? {} : { areas: newAreas, exam_label: job.new_exam?.code ?? '' },
    isEnabled: hasAssistant,
  });

  return (
    <FormDialog
      title={`Edit question ${item.index + 1}`}
      className="is-wide"
      onClose={onClose}
      onSubmit={save.run}
      isBusy={busy}
      error={save.error ?? discard.error}
      submitLabel="Save changes"
      footerExtra={
        <>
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
        </>
      }
    >
      <QuestionForm
        draft={draft}
        update={update}
        errors={errors}
        areas={areas}
        isCompact
        helper={hasAssistant ? helper : null}
        isAssistantUnavailable={!hasAssistant}
      />
    </FormDialog>
  );
}
