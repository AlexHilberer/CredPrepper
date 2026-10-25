import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import useFetch from '../hooks/useFetch.js';
import { describeProgress } from '../progress.js';
import ConfirmDialog from './ConfirmDialog.jsx';
import Status from './Status.jsx';

export default function ProgressPanel({ examSlug, questionsUrl }) {
  const { preferences } = useAuth().user;
  const [isConfirming, setIsConfirming] = useState(false);
  const progress = useFetch(
    () => api.progress(examSlug, { size: preferences.page_size, verifiedOnly: preferences.verified_only }),
    [examSlug],
  );
  const { data } = progress;
  if (progress.error) return <Status fetch={progress} />;
  if (!data?.enabled || data.answered === 0) return null;
  const { percentDone, percentCorrect } = describeProgress(data);

  return (
    <section className="exam-panel progress-panel" aria-label="Your progress">
      <div className="progress-text">
        <h2 className="panel-title">Your progress</h2>
        <p className="hint">{data.answered} of {data.total} questions checked · {percentCorrect}% answered correctly</p>
        <div className="progress-bar" role="progressbar" aria-label="Questions checked" aria-valuenow={percentDone} aria-valuemin="0" aria-valuemax="100"><span style={{ width: `${percentDone}%` }} /></div>
      </div>
      <div className="progress-actions">
        <Link to={`${questionsUrl}?page=${data.resume_page}`} className="button button-primary">Continue</Link>
        <button type="button" className="button button-text" onClick={() => setIsConfirming(true)}>Reset progress</button>
      </div>
      {isConfirming && (
        <ConfirmDialog
          title="Reset your progress?"
          message="Your progress in this exam is deleted. This cannot be undone."
          confirmLabel="Reset progress"
          onConfirm={async () => { await api.resetProgress(examSlug); progress.reload(); }}
          onClose={() => setIsConfirming(false)}
        />
      )}
    </section>
  );
}
