import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import { useAuth } from '../../shared/session/auth.jsx';
import { formatDateTime } from '../../shared/lib/format.js';
import { flagKindLabel, MAX_TEXT, validateResolution } from '../../domain/question/flags.js';
import { optimistically, withId, withoutId } from '../../shared/lib/optimistic.js';
import useFetch from '../../shared/hooks/useFetch.js';
import useIsStale from '../../shared/hooks/useIsStale.js';
import useAction from '../../shared/hooks/useAction.js';
import FlagReason from '../../domain/question/FlagReason.jsx';
import QuestionCard from '../../domain/question/QuestionCard.jsx';
import Chip from '../../shared/ui/Chip.jsx';
import Status from '../../shared/ui/Status.jsx';
import Switch from '../../shared/ui/Switch.jsx';
import { FieldError } from '../../shared/ui/FormBits.jsx';

function ResolveForm({ group, onHide, onRestore, onResolved }) {
  const [note, setNote] = useState('');
  const [retire, setRetire] = useState(group.kind === 'retired');
  const [errors, setErrors] = useState({});
  const { run, isBusy, error } = useAction(
    { label: 'Saving the decision', success: 'Decision saved.' },
    async decision => {
      await optimistically({
        apply: onHide,
        revert: onRestore,
        save: () =>
          api.resolveFlag(group.exam_slug, group.flag_id, {
            decision,
            note: note.trim(),
            retire: decision === 'accept' && retire,
          }),
      });
      onResolved(decision, decision === 'accept' && retire);
    },
  );

  function resolve(decision) {
    const found = validateResolution({ decision, note });
    setErrors(found);
    if (!Object.keys(found).length) run(decision);
  }

  return (
    <div className="flag-resolve">
      <label className="editor-field">
        <span className="editor-label">
          Your answer to the {group.flags.length > 1 ? `${group.flags.length} flaggers` : 'flagger'}
        </span>
        <span className="hint">
          Required when you deny (say why the question is right or still valid), optional when you accept.
        </span>
        <textarea
          className="editor-textarea"
          rows={3}
          maxLength={MAX_TEXT}
          value={note}
          onChange={event => setNote(event.target.value)}
        />
        <FieldError message={errors.note ?? error?.message} />
      </label>
      <div className="flag-resolve-actions">
        <Switch checked={retire} onChange={setRetire}>
          Retire this question when accepting
        </Switch>
        <button type="button" className="button button-primary" disabled={isBusy} onClick={() => resolve('accept')}>
          Accept flag
        </button>
        <button type="button" className="button button-text" disabled={isBusy} onClick={() => resolve('deny')}>
          Deny flag
        </button>
      </div>
    </div>
  );
}

/** Open flags of the exams the user maintains, one card per question and kind. */
export default function FlagReview({ exam, onExamChange, onChanged }) {
  const { refreshUser } = useAuth();
  const [notice, setNotice] = useState(null);
  const flags = useFetch(() => api.reviewFlags({ exam }), [exam]);
  const isSwitching = useIsStale(flags.data, exam);
  // an answered flag leaves the list at once (kept mounted, so a note typed for a failed save is
  // not lost); the list is read again when it runs empty
  const [hidden, setHidden] = useState(() => new Set());
  useEffect(() => setHidden(new Set()), [flags.data]);
  useEffect(() => {
    if (flags.data?.results.length > 0 && hidden.size >= flags.data.results.length) flags.reload();
  }, [hidden]); // eslint-disable-line react-hooks/exhaustive-deps
  const keyOf = group => `${group.question.id}-${group.kind}`;

  function resolved(group, decision, isRetired) {
    const where = `question ${group.question.number} of ${group.exam_code}`;
    setNotice({
      text:
        decision === 'deny'
          ? `Denied the flag on ${where}.`
          : `Accepted the flag on ${where}${isRetired ? ' and retired it' : ''}.`,
      editUrl:
        decision === 'accept' && group.kind === 'wrong_answer'
          ? `/${group.provider_slug}/${group.exam_slug}/questions/${group.question.id}/edit`
          : null,
    });
    refreshUser();
    onChanged();
  }

  return (
    <>
      {notice && (
        <p className="notice" role="status">
          {notice.text} {notice.editUrl && <Link to={notice.editUrl}>Edit the question now</Link>}
        </p>
      )}
      <Status isLoading={(flags.isLoading && !flags.data) || isSwitching} error={flags.error} />
      {flags.data && (
        <>
          <div className="toolbar">
            <label className="field">
              Exam
              <select value={exam} onChange={event => onExamChange(event.target.value)}>
                <option value="">All exams ({flags.data.exams.reduce((sum, item) => sum + item.count, 0)})</option>
                {flags.data.exams.map(item => (
                  <option key={item.slug} value={item.slug}>
                    {item.code} ({item.count})
                  </option>
                ))}
              </select>
            </label>
          </div>
          {!isSwitching && flags.data.count - hidden.size === 0 && <p className="message">No open flags.</p>}
          <div className={`question-list ${flags.isLoading ? 'is-loading' : ''}`}>
            {(isSwitching ? [] : flags.data.results).map(group => (
              <div key={keyOf(group)} className="review-item" hidden={hidden.has(keyOf(group))}>
                <div className="review-bar">
                  <span className="review-labels">
                    <Link to={`/${group.provider_slug}/${group.exam_slug}`} className="exam-code">
                      {group.exam_code}
                    </Link>
                    <Chip tone="danger">{flagKindLabel(group.kind)}</Chip>
                  </span>
                </div>
                <ul className="flag-list">
                  {group.flags.map(flag => (
                    <li key={flag.id} className="flag-item">
                      <div className="flag-item-head">
                        <strong>{flag.username}</strong>
                        <span className="hint">{formatDateTime(flag.created_at)}</span>
                      </div>
                      <FlagReason flag={flag} />
                    </li>
                  ))}
                </ul>
                <ResolveForm
                  group={group}
                  onHide={() => setHidden(previous => withId(previous, keyOf(group)))}
                  onRestore={() => setHidden(previous => withoutId(previous, keyOf(group)))}
                  onResolved={(decision, isRetired) => resolved(group, decision, isRetired)}
                />
                <QuestionCard
                  question={group.question}
                  isRevealedByDefault
                  isExplanationOpen
                  editUrl={`/${group.provider_slug}/${group.exam_slug}/questions/${group.question.id}/edit?review=1`}
                />
              </div>
            ))}
          </div>
        </>
      )}
    </>
  );
}
