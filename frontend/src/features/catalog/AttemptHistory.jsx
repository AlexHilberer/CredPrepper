import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { formatClock } from '../../domain/exam/examMode.js';
import { formatDateTime } from '../../shared/lib/format.js';
import useAction from '../../shared/hooks/useAction.js';
import useFetch from '../../shared/hooks/useFetch.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import Status from '../../shared/ui/Status.jsx';

export default function AttemptHistory({ examSlug }) {
  const [isConfirming, setIsConfirming] = useState(false);
  const attempts = useFetch(() => api.attempts(examSlug), [examSlug]);
  const remove = useAction({ label: 'Removing the attempt', success: 'Attempt removed.' }, async attemptId => {
    await api.deleteAttempt(examSlug, attemptId);
    attempts.reload();
  });
  const { data } = attempts;
  if (attempts.error) return <Status fetch={attempts} />;
  if (!data || data.length === 0) return null;

  return (
    <section className="exam-panel admin-card" aria-label="Exam history">
      <div className="catalog-head">
        <h2 className="panel-title">Exam history</h2>
        <button type="button" className="button button-text" onClick={() => setIsConfirming(true)}>
          Delete all
        </button>
      </div>
      <ErrorNote error={remove.error} />
      <table className="data-table">
        <thead>
          <tr>
            <th>Taken</th>
            <th className="number">Score</th>
            <th>Result</th>
            <th className="number">Time</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {data.map(attempt => (
            <tr key={attempt.id}>
              <td>{formatDateTime(attempt.taken_at)}</td>
              <td className="number">
                {attempt.points} / {attempt.max_points} · {attempt.percent}%
              </td>
              <td>
                <span className={`chip ${attempt.passed ? 'chip-success' : 'chip-danger'}`}>
                  {attempt.passed ? 'Passed' : 'Not passed'}
                </span>
              </td>
              <td className="number">
                {formatClock(attempt.time_used)} / {formatClock(attempt.time_limit)}
              </td>
              <td className="catalog-actions">
                <button
                  type="button"
                  className="card-action is-danger"
                  disabled={remove.isBusy}
                  onClick={() => remove.run(attempt.id)}
                >
                  Delete
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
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
    </section>
  );
}
