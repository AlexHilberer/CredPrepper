import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { changesTarget, choiceBody, choiceFromJob, isChoiceReady } from './examChoice.js';
import useAction from '../../shared/hooks/useAction.js';
import useFetch from '../../shared/hooks/useFetch.js';
import Dialog from '../../shared/ui/Dialog.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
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
    <Dialog title="Change exam or provider" onClose={onClose} isBusy={save.isBusy}>
      <div className="dialog-body">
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
            Pointing the import at another exam checks every question again, so the decisions you made in this review
            are reset.
          </p>
        )}
        <ErrorNote error={save.error} />
      </div>
      <footer className="dialog-footer dialog-footer-end">
        <button type="button" className="button button-text" onClick={onClose} disabled={save.isBusy}>
          Cancel
        </button>
        <button
          type="button"
          className="button button-primary"
          onClick={save.run}
          disabled={save.isBusy || !isChoiceReady(choice, job.kind === 'pdf')}
        >
          {save.isBusy ? 'Saving…' : 'Save'}
        </button>
      </footer>
    </Dialog>
  );
}
