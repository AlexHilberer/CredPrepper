import { useMemo, useState } from 'react';
import { analytics } from '../../analytics.js';
import { api } from '../../api.js';
import { useAuth } from '../../auth.jsx';
import useAction from '../../hooks/useAction.js';
import useFetch from '../../hooks/useFetch.js';
import ErrorNote from '../ErrorNote.jsx';
import Segmented from '../Segmented.jsx';
import Status from '../Status.jsx';

/** Step 2: which exam the questions belong to, an existing one or a new one that an admin approves later. */
export default function ImportDetails({ job, onStarted }) {
  const { user } = useAuth();
  const exams = useFetch(api.allExams, []);
  const providers = useFetch(api.providers, []);
  const [mode, setMode] = useState('existing');
  const [exam, setExam] = useState('');
  const [provider, setProvider] = useState('');
  const [code, setCode] = useState('');
  const [title, setTitle] = useState('');
  const sorted = useMemo(() => [...(exams.data ?? [])].sort((a, b) => `${a.provider_name} ${a.code}`.localeCompare(`${b.provider_name} ${b.code}`)), [exams.data]);
  const isReady = mode === 'existing' ? Boolean(exam) : Boolean(provider && code.trim() && title.trim());
  const start = useAction(async () => {
    analytics.trackEvent('import_started', { kind: job.kind, mode });
    await api.startImport(job.id, mode === 'existing' ? { exam } : { new_exam: { provider, code: code.trim(), title: title.trim() } });
    onStarted();
  });

  return (
    <form className="card import-details" onSubmit={event => { event.preventDefault(); if (isReady) start.run(); }}>
      <h2>Which exam are these questions for?</h2>
      <Segmented label="Existing or new exam" options={[['existing', 'An existing exam'], ['new', 'A new exam']]} value={mode} onChange={setMode} />
      <Status fetch={mode === 'existing' ? exams : providers} />
      {mode === 'existing' && exams.data && (
        <label className="field">
          Exam
          <select value={exam} onChange={event => setExam(event.target.value)}>
            <option value="">Choose an exam…</option>
            {sorted.map(item => <option key={item.slug} value={item.slug}>{item.provider_name} · {item.code} · {item.title}</option>)}
          </select>
        </label>
      )}
      {mode === 'new' && providers.data && (
        <>
          <label className="field">
            Provider
            <select value={provider} onChange={event => setProvider(event.target.value)}>
              <option value="">Choose a provider…</option>
              {providers.data.map(item => <option key={item.slug} value={item.slug}>{item.name}</option>)}
            </select>
          </label>
          <label className="field">
            Exam code
            <input value={code} onChange={event => setCode(event.target.value)} maxLength={120} placeholder="DP-700" />
          </label>
          <label className="field">
            Exam title
            <input value={title} onChange={event => setTitle(event.target.value)} maxLength={255} />
          </label>
          <p className="hint">{user.is_admin ? 'You are an admin, so you can add the exam yourself after the review.' : 'An admin approves a new exam before its questions are added. You can still review everything first.'}</p>
        </>
      )}
      <ErrorNote error={start.error} />
      <div className="form-actions">
        <button type="submit" className="button button-primary" disabled={!isReady || start.isBusy}>{start.isBusy ? 'Starting…' : 'Start processing'}</button>
      </div>
    </form>
  );
}
