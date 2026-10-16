import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api.js';
import Status from '../components/Status.jsx';
import { useAuth } from '../auth.jsx';
import { describeTime } from '../exportOptions.js';
import { FLAG_KINDS, outcomeLabel } from '../flags.js';
import useFetch from '../hooks/useFetch.js';
import { preview } from '../textPreview.js';

const CHIPS = { open: 'chip-muted', accepted: 'chip-success', denied: 'chip-danger' };

export default function MyFlags() {
  const { refreshUser } = useAuth();
  const [version, setVersion] = useState(0);
  const [error, setError] = useState(null);
  const flags = useFetch(() => api.myFlags(), [version]);
  const hasUnseen = (flags.data?.unseen ?? 0) > 0;

  useEffect(() => {
    if (!hasUnseen) return;
    api.flagsSeen().then(refreshUser).catch(() => {});
  }, [hasUnseen]);

  async function withdraw(flag) {
    setError(null);
    try {
      await api.withdrawFlag(flag.exam, flag.id);
      setVersion(current => current + 1);
    } catch (failure) {
      setError(failure.message);
    }
  }

  return (
    <>
      <h1 className="page-title">My flags</h1>
      <p className="editor-intro">Questions you reported as retired or wrong. A maintainer of the exam answers each flag, and the answer shows up here.</p>
      {error && <p className="field-error" role="alert">{error}</p>}
      <Status isLoading={flags.isLoading && !flags.data} error={flags.error} />
      {flags.data?.results.length === 0 && <p className="message">You have not flagged any question yet. Use Flag on a question when something looks outdated or wrong.</p>}
      <ul className="flag-list">
        {flags.data?.results.map(flag => (
          <li key={flag.id} className="flag-item">
            <div className="flag-item-head">
              <Link to={`/${flag.provider_slug}/${flag.exam_slug}/questions`} className="exam-code">{flag.exam_code}</Link>
              <strong>Question {flag.number}</strong>
              <span className="chip">{FLAG_KINDS[flag.kind].label}</span>
              <span className={`chip ${CHIPS[flag.status]}`}>{outcomeLabel(flag)}</span>
              {!flag.seen && <span className="chip chip-warning">New answer</span>}
              <span className="hint">flagged {describeTime(flag.created_at)}{flag.resolved_at ? ` · answered ${describeTime(flag.resolved_at)}` : ''}</span>
            </div>
            <div className="problem-preview">{preview(flag.stem)}</div>
            <p className="flag-reason">{flag.reason}</p>
            {flag.link && <a href={flag.link} target="_blank" rel="noopener noreferrer">{flag.link}</a>}
            {flag.status !== 'open' && (
              <p className="flag-reply"><strong>{flag.status === 'denied' ? 'Why the maintainer disagrees: ' : 'Maintainer: '}</strong>{flag.note || 'Accepted, no further comment.'}</p>
            )}
            {flag.status === 'open' && (
              <div><button type="button" className="button button-text" onClick={() => withdraw(flag)}>Withdraw</button></div>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
