import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { changesTarget, choiceBody, choiceFromJob, isChoiceReady } from './examChoice.js';
import useAction from '../../shared/hooks/useAction.js';
import useFetch from '../../shared/hooks/useFetch.js';
import FormDialog from '../../shared/ui/FormDialog.jsx';
import Status from '../../shared/ui/Status.jsx';
import ExamChoice from './ExamChoice.jsx';

/** Admins change the exam, provider or code of an import in review. */
export default function ExamChangeDialog({ job, onSaved, onClose }) {
  const exams = useFetch(api.allExams, []);
  const providers = useFetch(api.providers, []);
  const [choice, setChoice] = useState(choiceFromJob(job));
  const save = useAction({ label: 'Changing the exam', success: 'Exam details updated.' }, async () => {
    await api.updateImportExam(job.id, choiceBody(choice));
    onSaved();
    onClose();
  });
  const recheck = changesTarget(choice, job);
  return (
    <FormDialog
      title="Change exam or provider"
      onClose={onClose}
      onSubmit={save.run}
      isBusy={save.isBusy}
      error={save.error}
      submitLabel="Save"
      isDisabled={!isChoiceReady(choice, job.kind === 'pdf')}
    >
      <Status fetch={choice.mode === 'existing' ? exams : providers} />
      <ExamChoice
        value={choice}
        onChange={setChoice}
        exams={exams.data}
        providers={providers.data}
        areAreasRequired={job.kind === 'pdf'}
      />
      {recheck && (
        <p className="hint">
          Pointing the import at another exam checks every question again, so the decisions you made in this review are
          reset.
        </p>
      )}
    </FormDialog>
  );
}
