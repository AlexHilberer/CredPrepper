import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import { describeTime } from '../exportOptions.js';
import { FLAG_KINDS, MAX_TEXT, validateResolution } from '../flags.js';
import useFetch from '../hooks/useFetch.js';
import QuestionCard from './QuestionCard.jsx';
import Status from './Status.jsx';
import { FieldError } from './editor/FormBits.jsx';

function ResolveForm({ group, onResolved }) {
  const [note, setNote] = useState('');
  const [retire, setRetire] = useState(group.kind === 'retired');
  const [errors, setErrors] = useState({});
  const [isBusy, setIsBusy] = useState(false);

  async function resolve(decision) {
    const found = validateResolution({ decision, note });
    setErrors(found);
    if (Object.keys(found).length) return;
    setIsBusy(true);
    try {
      await api.resolveFlag(group.exam_slug, group.flag_id, { decision, note: note.trim(), retire: decision === 'accept' && retire });
      onResolved(decision, decision === 'accept' && retire);
    } catch (error) {
      setErrors({ note: error.message });
      setIsBusy(false);
    }
  }

  return (
    <div className="flag-resolve">
      <label className="editor-field">
        <span className="editor-label">Your answer to the {group.flags.length > 1 ? `${group.flags.length} flaggers` : 'flagger'}</span>
        <span className="hint">Required when you deny (say why the question is right or still valid), optional when you accept.</span>
        <textarea className="editor-textarea" rows={3} maxLength={MAX_TEXT} value={note} onChange={event => setNote(event.target.value)} />
        <FieldError message={errors.note} />
      </label>
      <div className="flag-resolve-actions">
        <label className="switch">
          <input type="checkbox" checked={retire} onChange={event => setRetire(event.target.checked)} />
          <span className="switch-track" aria-hidden="true" />
          Retire this question when accepting
        </label>
        <button type="button" className="button button-primary" disabled={isBusy} onClick={() => resolve('accept')}>Accept flag</button>
        <button type="button" className="button button-text" disabled={isBusy} onClick={() => resolve('deny')}>Deny flag</button>
      </div>
    </div>
  );
}

/** Open flags of the exams the user maintains, one card per question and kind. */
export default function FlagReview({ exam, onExamChange, onChanged }) {
  const { refreshUser } = useAuth();
  const [version, setVersion] = useState(0);
  const [notice, setNotice] = useState(null);
  const flags = useFetch(() => api.reviewFlags({ exam }), [exam, version]);

  function resolved(group, decision, isRetired) {
    const where = `question ${group.question.number} of ${group.exam_code}`;
    setNotice({
      text: decision === 'deny' ? `Denied the flag on ${where}.` : `Accepted the flag on ${where}${isRetired ? ' and retired it' : ''}.`,
      editUrl: decision === 'accept' && group.kind === 'wrong_answer' ? `/${group.provider_slug}/${group.exam_slug}/questions/${group.question.id}/edit` : null,
    });
    setVersion(count => count + 1);
    refreshUser();
    onChanged();
  }

  return (
    <>
      {notice && <p className="notice" role="status">{notice.text} {notice.editUrl && <Link to={notice.editUrl}>Edit the question now</Link>}</p>}
      <Status isLoading={flags.isLoading && !flags.data} error={flags.error} />
      {flags.data && (
        <>
          <div className="toolbar">
            <label className="field">
              Exam
              <select value={exam} onChange={event => onExamChange(event.target.value)}>
                <option value="">All exams ({flags.data.exams.reduce((sum, item) => sum + item.count, 0)})</option>
                {flags.data.exams.map(item => <option key={item.slug} value={item.slug}>{item.code} ({item.count})</option>)}
              </select>
            </label>
          </div>
          {flags.data.count === 0 && <p className="message">No open flags.</p>}
          <div className={`question-list ${flags.isLoading ? 'is-loading' : ''}`}>
            {flags.data.results.map(group => (
              <div key={`${group.question.id}-${group.kind}`} className="review-item">
                <div className="review-bar">
                  <span className="review-labels">
                    <Link to={`/${group.provider_slug}/${group.exam_slug}`} className="exam-code">{group.exam_code}</Link>
                    <span className="chip chip-danger">{FLAG_KINDS[group.kind].label}</span>
                  </span>
                </div>
                <ul className="flag-list">
                  {group.flags.map(flag => (
                    <li key={flag.id} className="flag-item">
                      <div className="flag-item-head"><strong>{flag.username}</strong><span className="hint">{describeTime(flag.created_at)}</span></div>
                      <p className="flag-reason">{flag.reason}</p>
                      {flag.link && <a href={flag.link} target="_blank" rel="noopener noreferrer">{flag.link}</a>}
                    </li>
                  ))}
                </ul>
                <ResolveForm group={group} onResolved={(decision, isRetired) => resolved(group, decision, isRetired)} />
                <QuestionCard question={group.question} isRevealedByDefault editUrl={`/${group.provider_slug}/${group.exam_slug}/questions/${group.question.id}/edit?review=1`} />
              </div>
            ))}
          </div>
        </>
      )}
    </>
  );
}
