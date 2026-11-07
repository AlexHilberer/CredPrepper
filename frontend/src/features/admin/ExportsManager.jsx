import { useState } from 'react';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import Status from '../../shared/ui/Status.jsx';
import { countStates, placementNotes, STATE_LABELS } from '../../domain/exam/exportOptions.js';
import { formatDateTime } from '../../shared/lib/format.js';
import useRebuildQueue from './useRebuildQueue.js';
import { finishedMessage } from './rebuildProgress.js';
import { searchExams } from '../../shared/lib/search.js';
import Icon from '../../shared/ui/Icon.jsx';

const CHIP = { ready: 'success', failed: 'danger', outdated: 'primary' };
const CONTENT_LABELS = { questions: 'Questions only', solutions: 'With solutions', explained: 'With explanations' };

function Summary({ variants }) {
  const counts = countStates(variants);
  const parts = ['outdated', 'missing', 'failed', 'building'].filter(state => counts[state]);
  return parts.length === 0 ? (
    <span className="chip chip-success">All up to date</span>
  ) : (
    parts.map(state => (
      <span key={state} className={`chip chip-${CHIP[state] ?? 'muted'}`}>
        {counts[state]} {STATE_LABELS[state].toLowerCase()}
      </span>
    ))
  );
}

function ExamExports({ exam, isBusy, onRebuild, onBuildOne }) {
  return (
    <details className="catalog-provider" open={exam.variants.some(variant => variant.state === 'failed') || undefined}>
      <summary>
        <span className="catalog-provider-name">
          <span className="exam-code">{exam.code}</span> <span className="catalog-title">{exam.title}</span>
        </span>
        <Summary variants={exam.variants} />
        <span className="catalog-actions">
          <button
            type="button"
            className="card-action"
            disabled={isBusy}
            onClick={event => {
              event.preventDefault();
              onRebuild('outdated', exam.slug);
            }}
          >
            <Icon name="refresh" />
            Build outdated
          </button>
          <button
            type="button"
            className="card-action"
            disabled={isBusy}
            onClick={event => {
              event.preventDefault();
              onRebuild('all', exam.slug);
            }}
          >
            <Icon name="refresh" />
            Rebuild all
          </button>
        </span>
      </summary>
      <table className="data-table">
        <thead>
          <tr>
            <th>PDF</th>
            <th>Status</th>
            <th>Built</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {exam.variants.map(variant => (
            <tr key={variant.key}>
              <td>
                {CONTENT_LABELS[variant.content]} <span className="hint">{placementNotes(variant).join(' · ')}</span>
              </td>
              <td>
                <span className={`chip chip-${CHIP[variant.state] ?? 'muted'}`}>{STATE_LABELS[variant.state]}</span>
                {variant.state === 'failed' && variant.error && (
                  <details className="export-error">
                    <summary>Why it failed</summary>
                    <pre>{variant.error}</pre>
                  </details>
                )}
              </td>
              <td>{formatDateTime(variant.generated_at)}</td>
              <td className="catalog-actions">
                {variant.state !== 'building' && (
                  <button type="button" className="card-action" onClick={() => onBuildOne(exam.slug, variant.key)}>
                    <Icon name="refresh" />
                    {variant.url ? 'Rebuild' : 'Build'}
                  </button>
                )}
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
        <strong>
          Queuing exams {queue.done} of {queue.total}…
        </strong>
        <div
          className="progress-bar"
          role="progressbar"
          aria-label="Queuing exams"
          aria-valuenow={queue.done}
          aria-valuemin="0"
          aria-valuemax={queue.total}
        >
          <span style={{ width: `${Math.round((queue.done / queue.total) * 100)}%` }} />
        </div>
      </div>
    );
  }
  if (progress.isRunning) {
    return (
      <div className="rebuild-banner" role="status">
        <strong>
          Building {progress.done} of {progress.total} PDFs…
        </strong>
        <div
          className="progress-bar"
          role="progressbar"
          aria-label="Building PDFs"
          aria-valuenow={progress.percent}
          aria-valuemin="0"
          aria-valuemax="100"
        >
          <span style={{ width: `${progress.percent}%` }} />
        </div>
        <span className="hint">You can leave this page; the worker keeps going.</span>
      </div>
    );
  }
  return null;
}

export default function ExportsManager() {
  const [search, setSearch] = useState('');
  const [isConfirmingAll, setIsConfirmingAll] = useState(false);
  const { exams, rows, counts, queue, finished, progress, error, rebuild, buildOne } = useRebuildQueue();
  const toBuild = counts.outdated + counts.missing + counts.failed;
  const visible = search.trim()
    ? searchExams(
        rows.map(exam => ({ ...exam, provider_name: exam.provider })),
        search,
      )
    : rows;
  const isBusy = queue !== null;
  const variantTotal = rows.reduce((total, exam) => total + exam.variants.length, 0);

  return (
    <section className="exam-panel admin-card">
      <div className="catalog-head">
        <h2 className="panel-title">PDF exports</h2>
        <input
          className="search"
          type="search"
          placeholder="Search exams"
          value={search}
          onChange={event => setSearch(event.target.value)}
          aria-label="Search exports"
        />
        <button
          type="button"
          className="button button-primary"
          onClick={() => rebuild('outdated')}
          disabled={isBusy || !toBuild}
        >
          {isBusy ? 'Queuing…' : `Build ${toBuild || 'nothing'} outdated`}
        </button>
        <button type="button" className="button button-text" onClick={() => setIsConfirmingAll(true)} disabled={isBusy}>
          Rebuild everything
        </button>
      </div>
      <p className="hint">
        Everything is rebuilt every Sunday. A PDF turns outdated when a question of its exam is added, edited, verified
        or deleted. {counts.outdated} outdated, {counts.missing} not built, {counts.failed} failed, {counts.building}{' '}
        building.
      </p>
      <ProgressBanner queue={queue} progress={progress} />
      {finished && (
        <p className="notice" role="status">
          {finishedMessage(finished)}
        </p>
      )}
      <ErrorNote error={error} />
      <Status fetch={exams} />
      {exams.data &&
        visible.map(exam => (
          <ExamExports key={exam.slug} exam={exam} isBusy={isBusy} onRebuild={rebuild} onBuildOne={buildOne} />
        ))}
      {isConfirmingAll && (
        <ConfirmDialog
          title="Rebuild everything?"
          message={`Rebuild all ${variantTotal} PDFs? This keeps the worker busy for hours.`}
          confirmLabel="Rebuild everything"
          onConfirm={() => {
            rebuild('all');
          }}
          onClose={() => setIsConfirmingAll(false)}
        />
      )}
    </section>
  );
}
