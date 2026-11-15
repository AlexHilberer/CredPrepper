import { analytics } from '../../shared/lib/analytics.js';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import { continueUrl, describeProgress } from './progress.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import Status from '../../shared/ui/Status.jsx';
import Icon from '../../shared/ui/Icon.jsx';

export default function ProgressPanel({ examSlug, questionsUrl, progress }) {
  const [isConfirming, setIsConfirming] = useState(false);
  const { data } = progress;
  if (progress.error) return <Status fetch={progress} />;
  if (!data?.enabled || data.answered === 0) return null;
  const { percentDone, percentCorrect } = describeProgress(data);

  return (
    <section className="exam-panel progress-panel" aria-label="Your progress">
      <div className="progress-text">
        <h2 className="panel-title">Your progress</h2>
        <p className="hint">
          {data.answered} of {data.total} questions checked · {percentCorrect}% answered correctly
        </p>
        <div
          className="progress-bar"
          role="progressbar"
          aria-label="Questions checked"
          aria-valuenow={percentDone}
          aria-valuemin="0"
          aria-valuemax="100"
        >
          <span style={{ width: `${percentDone}%` }} />
        </div>
      </div>
      <div className="progress-actions">
        <Link to={continueUrl(questionsUrl, data)} className="button button-primary">
          Continue
        </Link>
        <button type="button" className="button button-text" onClick={() => setIsConfirming(true)}>
          <Icon name="undo" />
          Reset progress
        </button>
      </div>
      {isConfirming && (
        <ConfirmDialog
          title="Reset your progress?"
          message="Your progress in this exam is deleted. This cannot be undone."
          confirmLabel="Reset progress"
          onConfirm={async () => {
            await api.resetProgress(examSlug);
            analytics.trackEvent('progress_reset');
            progress.reload();
          }}
          onClose={() => setIsConfirming(false)}
        />
      )}
    </section>
  );
}
