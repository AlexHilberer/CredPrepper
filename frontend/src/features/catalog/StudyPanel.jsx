import { analytics } from '../../shared/lib/usageEvents.js';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import Icon from '../../shared/ui/Icon.jsx';
import ProgressBar from '../../shared/ui/ProgressBar.jsx';
import AttemptHistory from '../../domain/exam/AttemptHistory.jsx';
import Status from '../../shared/ui/Status.jsx';
import { loadSession } from '../../domain/exam/examSession.js';
import { modeUrl } from './studyPanel.js';
import { continueUrl, describeProgress } from './progress.js';

const MODES = [
  { mode: 'practice', label: 'Practice' },
  { mode: 'cards', label: 'Index cards' },
  { mode: 'exam', label: 'Exam' },
];

function ModeTile({ icon, title, text, to, action, children }) {
  return (
    <div className="study-tile">
      <h3>
        <Icon name={icon} />
        {title}
      </h3>
      <p className="hint">{text}</p>
      {children}
      <Link to={to} className="button button-primary">
        <Icon name="arrow-right" />
        {action}
      </Link>
    </div>
  );
}

/**
 * The way into the three study modes of an exam. What narrows the questions (tags, difficult, memory) is chosen
 * when a mode starts, and the numbers about the person's results are on the statistics page.
 */
export default function StudyPanel({ exam, providerSlug, user, progress }) {
  const [isConfirming, setIsConfirming] = useState(false);
  const examUrl = `/${providerSlug}/${exam.slug}`;
  const data = progress.data;
  const isTracked = Boolean(data?.enabled);
  const hasProgress = isTracked && data.answered > 0;
  const verified = exam.status_counts.Verified;
  const { percentDone, percentCorrect } = data ? describeProgress(data) : { percentDone: 0, percentCorrect: 0 };

  return (
    <section className="exam-panel study-panel" aria-label="Study">
      <h2 className="panel-title">Study</h2>
      <div className="study-tiles">
        <ModeTile
          icon="book"
          title="Practice"
          text={
            isTracked
              ? `${data.answered} of ${data.total} checked${hasProgress ? ` · ${percentCorrect}% correct` : ''}`
              : 'Work through the questions at your own pace, with solutions on request.'
          }
          to={hasProgress ? continueUrl(`${examUrl}/questions`, data) : modeUrl(examUrl, 'practice')}
          action={hasProgress ? 'Continue practicing' : 'Start practicing'}
        >
          {isTracked && <ProgressBar done={percentDone} total={100} label="Questions checked" />}
          {hasProgress && (
            <button type="button" className="button button-text study-reset" onClick={() => setIsConfirming(true)}>
              <Icon name="undo" />
              Reset progress
            </button>
          )}
        </ModeTile>
        {verified > 0 && (
          <ModeTile
            icon="cards"
            title="Index cards"
            text="One question at a time. The ones you know less well come back more often."
            to={modeUrl(examUrl, 'cards')}
            action="Start cards"
          />
        )}
        {verified > 0 && (
          <ModeTile
            icon="clock"
            title="Exam"
            text="A timed mock exam with a pass mark. You see the solutions at the end."
            to={modeUrl(examUrl, 'exam')}
            action={loadSession(user.id, exam.slug) ? 'Resume exam' : 'Start exam'}
          >
            <AttemptHistory examSlug={exam.slug} />
          </ModeTile>
        )}
      </div>
      <Status fetch={progress} />
      <div className="study-footer">
        <Link to={`${examUrl}/statistics`} className="button button-text">
          <Icon name="chart" />
          Statistics and tags
        </Link>
      </div>
      {isConfirming && (
        <ConfirmDialog
          title="Reset your progress?"
          message="Your progress in this exam is deleted. This cannot be undone."
          confirmLabel="Reset progress"
          onConfirm={async () => {
            await api.resetProgress(exam.slug);
            analytics.trackEvent('progress_reset');
            progress.reload();
          }}
          onClose={() => setIsConfirming(false)}
        />
      )}
    </section>
  );
}
