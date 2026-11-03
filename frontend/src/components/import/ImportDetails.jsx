import { useState } from 'react';
import { analytics } from '../../analytics.js';
import { api } from '../../api.js';
import { useAuth } from '../../auth.jsx';
import { choiceBody, emptyChoice, isChoiceReady } from '../../examChoice.js';
import useAction from '../../hooks/useAction.js';
import useFetch from '../../hooks/useFetch.js';
import ErrorNote from '../ErrorNote.jsx';
import Status from '../Status.jsx';
import ExamChoice from './ExamChoice.jsx';

/** Step 2: which exam the questions belong to, an existing one or a new one that an admin approves later. */
export default function ImportDetails({ job, onStarted }) {
  const { user } = useAuth();
  const exams = useFetch(api.allExams, []);
  const providers = useFetch(api.providers, []);
  const [choice, setChoice] = useState(emptyChoice());
  const [isStarted, setIsStarted] = useState(false);
  const isPdf = job.kind === 'pdf';
  const isReady = isChoiceReady(choice, isPdf);
  const start = useAction({ label: 'Starting the import', success: 'Processing started. You can leave this page; it carries on in the background.' }, async () => {
    analytics.trackEvent('import_started', { kind: job.kind, mode: choice.mode });
    await api.startImport(job.id, choiceBody(choice));
    setIsStarted(true); // the form stays locked until the page shows the running job
    onStarted();
  });

  return (
    <form className="card import-details" onSubmit={event => { event.preventDefault(); if (isReady) start.run(); }}>
      <h2>Which exam are these questions for?</h2>
      <Status fetch={choice.mode === 'existing' ? exams : providers} />
      <ExamChoice value={choice} onChange={setChoice} exams={exams.data} providers={providers.data} areAreasRequired={isPdf} />
      {choice.mode === 'new' && (
        <p className="hint">{user.is_admin ? 'You are an admin, so you can add the exam (and a new provider) yourself after the review.' : 'An admin approves a new exam, and a new provider, before its questions are added. You can still review everything first.'}</p>
      )}
      <ErrorNote error={start.error} />
      <div className="form-actions">
        <button type="submit" className="button button-primary" disabled={!isReady || start.isBusy || isStarted}>{start.isBusy || isStarted ? 'Starting…' : 'Start processing'}</button>
      </div>
    </form>
  );
}
