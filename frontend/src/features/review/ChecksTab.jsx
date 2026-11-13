import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import { useAuth } from '../../shared/session/auth.jsx';
import useAction from '../../shared/hooks/useAction.js';
import useFetch from '../../shared/hooks/useFetch.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import Icon from '../../shared/ui/Icon.jsx';
import Status from '../../shared/ui/Status.jsx';
import CheckResult from './CheckResult.jsx';
import ExamPicker from './ExamPicker.jsx';
import usePollWhile from './usePollWhile.js';
import {
  DEFAULT_LIMIT,
  EXAM_POLL_MS,
  nextRun,
  parseLimit,
  sortFindings,
  startRun,
  summaryRows,
  verdictChipClass,
  verdictLabel,
} from './checks.js';

const STOPPED = {
  done: 'Finished.',
  stalled: 'Nothing changed for a while, so this page stopped waiting. The checks may still be running; reload later.',
};

/** Checks the questions of an exam against its provider's documentation and lists the ones that need a look. */
export default function ChecksTab({ exam, onExamChange }) {
  const { user } = useAuth();
  const exams = useFetch(api.allExams, []);
  const mine = useMemo(
    () => (exams.data ?? []).filter(item => user.is_admin || user.maintained_exams?.includes(item.slug)),
    [exams.data, user],
  );
  const provider = (exams.data ?? []).find(item => item.slug === exam)?.provider;
  const loaded = useFetch(() => (exam ? api.examChecks(exam) : Promise.resolve(null)), [exam]);
  const [live, setLive] = useState(null);
  const [run, setRun] = useState(null);
  const [limitText, setLimitText] = useState(String(DEFAULT_LIMIT));
  const [isAsking, setIsAsking] = useState(false);
  useEffect(() => {
    setLive(null);
    setRun(null);
  }, [exam]);
  useEffect(() => setLive(null), [loaded.data]);
  const data = live ?? loaded.data;
  const limit = parseLimit(limitText);

  const start = useAction({ label: 'Queuing the checks' }, async () => {
    const { queued } = await api.checkExam(exam, limit);
    if (queued > 0) setRun(startRun(queued, data));
    else setRun({ status: 'done', queued: 0 });
  });
  usePollWhile(
    run?.status === 'running',
    async () => {
      const next = await api.examChecks(exam);
      setLive(next);
      setRun(nextRun(run, next));
    },
    EXAM_POLL_MS,
  );
  const done = run && data ? Math.max(0, data.checked - (run.startChecked ?? data.checked)) : 0;
  const findings = sortFindings(data?.findings ?? []);

  return (
    <section className="checks-tab">
      <div className="toolbar">
        <ExamPicker exams={mine} exam={exam} onChange={onExamChange} searchLabel="Search exams for checks" />
      </div>
      <Status fetch={exams} />
      {!exam && mine.length > 0 && <p className="message">Choose an exam to check its questions.</p>}
      {!exam && exams.data && mine.length === 0 && <p className="message">You do not maintain any exam.</p>}
      {exam && <Status isLoading={loaded.isLoading && !data} error={loaded.error} />}
      {data && (
        <>
          <p className="hint">
            {data.checkable
              ? 'Questions are checked against Microsoft Learn.'
              : 'This provider has no documentation source yet, so its questions cannot be checked.'}
          </p>
          {data.checkable && (
            <>
              <p className="hint" role="status">
                {data.checked} checked, {data.pending} not checked yet.
              </p>
              {summaryRows(data.summary).length > 0 && (
                <ul className="check-summary">
                  {summaryRows(data.summary).map(([verdict, count]) => (
                    <li key={verdict}>
                      <span className={verdictChipClass(verdict)}>{verdictLabel(verdict)}</span> {count}
                    </li>
                  ))}
                </ul>
              )}
              {user.is_admin && (
                <div className="toolbar">
                  <label className="field">
                    How many
                    <input
                      type="number"
                      min="1"
                      step="1"
                      value={limitText}
                      onChange={event => setLimitText(event.target.value)}
                      aria-invalid={limit === null}
                    />
                  </label>
                  <button
                    type="button"
                    className="button button-primary"
                    onClick={() => setIsAsking(true)}
                    disabled={limit === null || data.pending === 0 || start.isBusy || run?.status === 'running'}
                  >
                    <Icon name="verify" />
                    Check unchecked questions
                  </button>
                </div>
              )}
              {run?.status === 'running' && (
                <p className="hint" role="status">
                  Checking: {done} of {run.queued} done…
                </p>
              )}
              {run && run.status !== 'running' && (
                <p className="hint" role="status">
                  {run.queued === 0 ? 'Nothing to check.' : STOPPED[run.status]}
                </p>
              )}
              {findings.length === 0 && data.checked > 0 && <p className="message">No question needs a look.</p>}
              <ul className="check-findings">
                {findings.map(finding => (
                  <li key={finding.number} className="check-finding">
                    <Link to={`/${provider}/${exam}/questions/${exam}.${finding.number}/edit?review=1`}>
                      Question #{finding.number}
                    </Link>
                    <CheckResult check={finding} />
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
      {isAsking && (
        <ConfirmDialog
          title="Check questions?"
          message={`Up to ${limit} unchecked questions are sent to the model, about 8 seconds each and 3 at a time. This costs model time.`}
          confirmLabel="Start checking"
          onConfirm={start.run}
          onClose={() => setIsAsking(false)}
        />
      )}
    </section>
  );
}
