import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import useFetch from '../hooks/useFetch.js';
import { describeProgress } from '../progress.js';

export default function ProgressPanel({ examSlug, questionsUrl }) {
  const { preferences } = useAuth().user;
  const [version, setVersion] = useState(0);
  const { data } = useFetch(
    () => api.progress(examSlug, { size: preferences.page_size, verifiedOnly: preferences.verified_only }),
    [examSlug, version],
  );
  if (!data?.enabled || data.answered === 0) return null;
  const { percentDone, percentCorrect } = describeProgress(data);

  async function reset() {
    if (!window.confirm('Reset your progress in this exam? This cannot be undone.')) return;
    await api.resetProgress(examSlug);
    setVersion(current => current + 1);
  }

  return (
    <section className="exam-panel progress-panel" aria-label="Your progress">
      <div className="progress-text">
        <h2 className="panel-title">Your progress</h2>
        <p className="hint">{data.answered} of {data.total} questions checked · {percentCorrect}% answered correctly</p>
        <div className="progress-bar" role="progressbar" aria-valuenow={percentDone} aria-valuemin="0" aria-valuemax="100"><span style={{ width: `${percentDone}%` }} /></div>
      </div>
      <div className="progress-actions">
        <Link to={`${questionsUrl}?page=${data.resume_page}`} className="button button-primary">Continue</Link>
        <button type="button" className="button button-text" onClick={reset}>Reset progress</button>
      </div>
    </section>
  );
}
