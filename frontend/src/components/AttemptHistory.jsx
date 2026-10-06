import { useState } from 'react';
import { api } from '../api.js';
import { formatClock } from '../examMode.js';
import { describeTime } from '../exportOptions.js';
import useFetch from '../hooks/useFetch.js';

export default function AttemptHistory({ examSlug }) {
  const [version, setVersion] = useState(0);
  const { data } = useFetch(() => api.attempts(examSlug), [examSlug, version]);
  if (!data || data.length === 0) return null;

  async function remove(attemptId) {
    await api.deleteAttempt(examSlug, attemptId);
    setVersion(current => current + 1);
  }

  async function clear() {
    if (!window.confirm('Delete your whole exam history for this exam?')) return;
    await api.clearAttempts(examSlug);
    setVersion(current => current + 1);
  }

  return (
    <section className="exam-panel admin-card" aria-label="Exam history">
      <div className="catalog-head">
        <h2 className="panel-title">Exam history</h2>
        <button type="button" className="button button-text" onClick={clear}>Delete all</button>
      </div>
      <table className="data-table">
        <thead><tr><th>Taken</th><th className="number">Score</th><th>Result</th><th className="number">Time</th><th /></tr></thead>
        <tbody>
          {data.map(attempt => (
            <tr key={attempt.id}>
              <td>{describeTime(attempt.taken_at)}</td>
              <td className="number">{attempt.points} / {attempt.max_points} · {attempt.percent}%</td>
              <td><span className={`chip ${attempt.passed ? 'chip-success' : 'chip-danger'}`}>{attempt.passed ? 'Passed' : 'Not passed'}</span></td>
              <td className="number">{formatClock(attempt.time_used)} / {formatClock(attempt.time_limit)}</td>
              <td className="catalog-actions"><button type="button" className="card-action is-danger" onClick={() => remove(attempt.id)}>Delete</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
