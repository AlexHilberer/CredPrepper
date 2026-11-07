import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import ErrorNote from '../../shared/ui/ErrorNote.jsx';
import Status from '../../shared/ui/Status.jsx';
import { useAuth } from '../../shared/session/auth.jsx';
import { formatDateTime } from '../../shared/lib/format.js';
import { flagKindLabel, outcomeLabel } from '../../domain/question/flags.js';
import useAction from '../../shared/hooks/useAction.js';
import useFetch from '../../shared/hooks/useFetch.js';
import { preview } from '../../shared/lib/textPreview.js';
import PageTitle from '../../shared/ui/PageTitle.jsx';

const CHIPS = { open: '', accepted: 'chip-success', denied: 'chip-danger' };

export default function MyFlags() {
  const { refreshUser } = useAuth();
  const flags = useFetch(() => api.myFlags(), []);
  const hasUnseen = (flags.data?.unseen ?? 0) > 0;

  useEffect(() => {
    if (!hasUnseen) return;
    api
      .flagsSeen()
      .then(refreshUser)
      .catch(failure => console.warn('The flags could not be marked as seen', failure));
  }, [hasUnseen]);

  const withdraw = useAction({ label: 'Withdrawing the flag', success: 'Flag withdrawn.' }, async flag => {
    await api.withdrawFlag(flag.exam, flag.id);
    flags.reload();
  });

  return (
    <>
      <PageTitle>My flags</PageTitle>
      <p className="editor-intro">
        Questions you reported as retired or wrong. A maintainer of the exam answers each flag, and the answer shows up
        here.
      </p>
      <ErrorNote error={withdraw.error} />
      <Status fetch={flags} />
      {flags.data?.results.length === 0 && (
        <p className="message">
          You have not flagged any question yet. Use Flag on a question when something looks outdated or wrong.
        </p>
      )}
      <ul className="flag-list">
        {flags.data?.results.map(flag => (
          <li key={flag.id} className="flag-item">
            <div className="flag-item-head">
              <Link to={`/${flag.provider_slug}/${flag.exam_slug}/questions`} className="exam-code">
                {flag.exam_code}
              </Link>
              <strong>Question {flag.number}</strong>
              <span className="chip">{flagKindLabel(flag.kind)}</span>
              <span className={`chip ${CHIPS[flag.status]}`}>{outcomeLabel(flag)}</span>
              {!flag.seen && <span className="chip chip-warning">New answer</span>}
              <span className="hint">
                flagged {formatDateTime(flag.created_at)}
                {flag.resolved_at ? ` · answered ${formatDateTime(flag.resolved_at)}` : ''}
              </span>
            </div>
            <div className="problem-preview">{preview(flag.stem)}</div>
            <p className="flag-reason">{flag.reason}</p>
            {flag.link && (
              <a href={flag.link} target="_blank" rel="noopener noreferrer">
                {flag.link}
              </a>
            )}
            {flag.status !== 'open' && (
              <p className="flag-reply">
                <strong>{flag.status === 'denied' ? 'Why the maintainer disagrees: ' : 'Maintainer: '}</strong>
                {flag.note || 'Accepted, no further comment.'}
              </p>
            )}
            {flag.status === 'open' && (
              <div>
                <button
                  type="button"
                  className="button button-text"
                  onClick={() => withdraw.run(flag)}
                  disabled={withdraw.isBusy}
                >
                  Withdraw
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
