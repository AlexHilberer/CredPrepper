import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { formatClock } from './examMode.js';
import { formatDateTime } from '../../shared/lib/format.js';
import useAction from '../../shared/hooks/useAction.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import Status from '../../shared/ui/Status.jsx';

/**
 * The person's earlier attempts of an exam (`attempts` from `useAttempts`) as a fold-out, with delete one or all. In the Exam tile of the exam page it
 * starts shut; `standalone` (the start page of exam mode) makes it a panel of its own, open.
 */
export default function AttemptHistory({ examSlug, attempts, standalone = false, embedded = false, showLast = true }) {
  const [isConfirming, setIsConfirming] = useState(false);
  const remove = useAction({ label: 'Removing the attempt', success: 'Attempt removed.' }, async attemptId => {
    await api.deleteAttempt(examSlug, attemptId);
    attempts.reload();
  });
  const { data } = attempts;
  if (attempts.error) return <Status fetch={attempts} />;
  if (!data || data.length === 0) return null;
  const last = data[0];

  return (
    <details className={`study-history ${standalone ? 'exam-panel' : ''}`} open={standalone || embedded || undefined}>
      <summary>
        Exam history ({data.length})
        {showLast && (
          <>
            {' '}
            · last <span className={`chip ${last.passed ? 'chip-success' : 'chip-danger'}`}>{last.percent}%</span>
          </>
        )}
      </summary>
      <ErrorNote error={remove.error} />
      <ul className="attempt-list">
        {data.map(attempt => (
          <li key={attempt.id}>
            <span className="attempt-when">{formatDateTime(attempt.taken_at)}</span>
            <span className="attempt-score">
              {attempt.points} / {attempt.max_points} · {attempt.percent}%
            </span>
            <span className={`chip ${attempt.passed ? 'chip-success' : 'chip-danger'}`}>
              {attempt.passed ? 'Passed' : 'Not passed'}
            </span>
            <span className="hint">
              {formatClock(attempt.time_used)} / {formatClock(attempt.time_limit)}
            </span>
            <button
              type="button"
              className="card-action is-danger"
              disabled={remove.isBusy}
              onClick={() => remove.run(attempt.id)}
            >
              Delete
            </button>
          </li>
        ))}
      </ul>
      <button type="button" className="button button-text" onClick={() => setIsConfirming(true)}>
        Delete all
      </button>
      {isConfirming && (
        <ConfirmDialog
          title="Delete your exam history?"
          message="All your attempts for this exam are deleted."
          confirmLabel="Delete all"
          onConfirm={async () => {
            await api.clearAttempts(examSlug);
            attempts.reload();
          }}
          onClose={() => setIsConfirming(false)}
        />
      )}
    </details>
  );
}
