import { useEffect, useState } from 'react';
import { api } from '../../api.js';
import Status from '../../components/Status.jsx';
import { countStates, describeTime, placementNotes, STATE_LABELS } from '../../exportOptions.js';
import useFetch from '../../hooks/useFetch.js';
import { examsToQueue, rebuildProgress } from '../../rebuildProgress.js';
import { searchExams } from '../../search.js';

const CHIP = { ready: 'success', failed: 'danger', outdated: 'primary' };
const POLL_MS = 8000;
const CONTENT_LABELS = { questions: 'Questions only', solutions: 'With solutions', explained: 'With explanations' };

function Summary({ variants }) {
  const counts = countStates(variants);
  const parts = ['outdated', 'missing', 'failed', 'building'].filter(state => counts[state]);
  return parts.length === 0
    ? <span className="chip chip-success">All up to date</span>
    : parts.map(state => <span key={state} className={`chip chip-${CHIP[state] ?? 'muted'}`}>{counts[state]} {STATE_LABELS[state].toLowerCase()}</span>);
}

function ExamExports({ exam, isBusy, onRebuild, onBuildOne }) {
  return (
    <details className="catalog-provider" open={exam.variants.some(variant => variant.state === 'failed') || undefined}>
      <summary>
        <span className="catalog-provider-name"><span className="exam-code">{exam.code}</span> <span className="catalog-title">{exam.title}</span></span>
        <Summary variants={exam.variants} />
        <span className="catalog-actions">
          <button type="button" className="card-action" disabled={isBusy} onClick={event => { event.preventDefault(); onRebuild('outdated', exam.slug); }}>Build outdated</button>
          <button type="button" className="card-action" disabled={isBusy} onClick={event => { event.preventDefault(); onRebuild('all', exam.slug); }}>Rebuild all</button>
        </span>
      </summary>
      <table className="data-table">
        <thead><tr><th>PDF</th><th>Status</th><th>Built</th><th /></tr></thead>
        <tbody>
          {exam.variants.map(variant => (
            <tr key={variant.key}>
              <td>{CONTENT_LABELS[variant.content]} <span className="hint">{placementNotes(variant).join(' · ')}</span></td>
              <td>
                <span className={`chip chip-${CHIP[variant.state] ?? 'muted'}`}>{STATE_LABELS[variant.state]}</span>
                {variant.state === 'failed' && variant.error && (
                  <details className="export-error"><summary>Why it failed</summary><pre>{variant.error}</pre></details>
                )}
              </td>
              <td>{describeTime(variant.generated_at)}</td>
              <td className="catalog-actions">
                {variant.state !== 'building' && <button type="button" className="card-action" onClick={() => onBuildOne(exam.slug, variant.key)}>{variant.url ? 'Rebuild' : 'Build'}</button>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}

function ProgressBanner({ queue, progress }) {
  if (queue) {
    return (
      <div className="rebuild-banner" role="status">
        <strong>Queuing exams {queue.done} of {queue.total}…</strong>
        <div className="progress-bar"><span style={{ width: `${Math.round((queue.done / queue.total) * 100)}%` }} /></div>
      </div>
    );
  }
  if (progress.isRunning) {
    return (
      <div className="rebuild-banner" role="status">
        <strong>Building {progress.done} of {progress.total} PDFs…</strong>
        <div className="progress-bar" role="progressbar" aria-valuenow={progress.percent} aria-valuemin="0" aria-valuemax="100"><span style={{ width: `${progress.percent}%` }} /></div>
        <span className="hint">You can leave this page; the worker keeps going.</span>
      </div>
    );
  }
  return null;
}

export default function ExportsManager() {
  const [version, setVersion] = useState(0);
  const [search, setSearch] = useState('');
  const [queue, setQueue] = useState(null);
  const [queued, setQueued] = useState(0);
  const [message, setMessage] = useState(null);
  const [error, setError] = useState(null);
  const exams = useFetch(api.adminExports, [version]);
  const rows = exams.data ?? [];
  const counts = countStates(rows.flatMap(exam => exam.variants));
  const toBuild = counts.outdated + counts.missing + counts.failed;
  const progress = rebuildProgress(queued, counts.building);
  const visible = search.trim() ? searchExams(rows.map(exam => ({ ...exam, provider_name: exam.provider })), search) : rows;
  const isBusy = queue !== null;

  useEffect(() => {
    if (!counts.building) return undefined;
    const timer = setTimeout(() => setVersion(current => current + 1), POLL_MS);
    return () => clearTimeout(timer);
  }, [counts.building, version]);

  useEffect(() => {
    if (queued && !counts.building && exams.data && !isBusy) {
      setMessage(counts.failed ? `Finished. ${counts.failed} PDF${counts.failed === 1 ? ' is' : 's are'} in a failed state; open its exam to see why.` : 'Finished. Every PDF is up to date.');
      setQueued(0);
    }
  }, [queued, counts.building, counts.failed, exams.data, isBusy]);

  async function rebuild(mode, onlySlug = null) {
    const targets = examsToQueue(rows, mode, onlySlug);
    if (!onlySlug && mode === 'all' && !window.confirm(`Rebuild all ${rows.reduce((total, exam) => total + exam.variants.length, 0)} PDFs? This keeps the worker busy for hours.`)) return;
    if (targets.length === 0) return;
    setError(null);
    setMessage(null);
    let total = 0;
    try {
      for (const [index, slug] of targets.entries()) {
        setQueue({ done: index, total: targets.length });
        total += (await api.refreshExports({ mode, exam: slug })).queued;
      }
      setQueued(current => current + total);
    } catch (queueError) {
      setError(`Queuing stopped after ${total} PDFs: ${queueError.message}`);
      setQueued(current => current + total);
    }
    setQueue(null);
    setVersion(current => current + 1);
  }

  async function buildOne(slug, key) {
    setError(null);
    try {
      await api.buildExport(slug, key);
      setQueued(current => current + 1);
      setVersion(current => current + 1);
    } catch (buildError) {
      setError(buildError.message);
    }
  }

  return (
    <section className="exam-panel admin-card">
      <div className="catalog-head">
        <h2 className="panel-title">PDF exports</h2>
        <input className="search" type="search" placeholder="Search exams" value={search} onChange={event => setSearch(event.target.value)} aria-label="Search exports" />
        <button type="button" className="button button-primary" onClick={() => rebuild('outdated')} disabled={isBusy || !toBuild}>{isBusy ? 'Queuing…' : `Build ${toBuild || 'nothing'} outdated`}</button>
        <button type="button" className="button button-text" onClick={() => rebuild('all')} disabled={isBusy}>Rebuild everything</button>
      </div>
      <p className="hint">
        Everything is rebuilt every Sunday. A PDF turns outdated when a question of its exam is added, edited, verified or deleted.
        {' '}{counts.outdated} outdated, {counts.missing} not built, {counts.failed} failed, {counts.building} building.
      </p>
      <ProgressBanner queue={queue} progress={progress} />
      {message && <p className="notice" role="status">{message}</p>}
      {error && <p className="field-error" role="alert">{error}</p>}
      <Status isLoading={exams.isLoading && !exams.data} error={exams.error} />
      {exams.data && visible.map(exam => <ExamExports key={exam.slug} exam={exam} isBusy={isBusy} onRebuild={rebuild} onBuildOne={buildOne} />)}
    </section>
  );
}
