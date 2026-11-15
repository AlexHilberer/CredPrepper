import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import { DEFAULT_PAGE_SIZE } from '../../shared/lib/pagination.js';
import { useAuth } from '../../shared/session/auth.jsx';
import useAction from '../../shared/hooks/useAction.js';
import useClampedPage from '../../shared/hooks/useClampedPage.js';
import useFetch from '../../shared/hooks/useFetch.js';
import ConfirmDialog from '../../shared/ui/ConfirmDialog.jsx';
import Icon from '../../shared/ui/Icon.jsx';
import Pagination from '../../shared/ui/Pagination.jsx';
import Segmented from '../../shared/ui/Segmented.jsx';
import Status from '../../shared/ui/Status.jsx';
import PreviousVersion from '../../domain/question/PreviousVersion.jsx';
import CheckResult from './CheckResult.jsx';
import ExamPicker from './ExamPicker.jsx';
import usePollWhile from './usePollWhile.js';
import { EXAM_POLL_MS, excerpt, nextRun, startRun, summaryRows, verdictChipClass, verdictLabel } from './checks.js';

const STOPPED = {
  done: 'Finished.',
  stalled: 'Nothing changed for a while, so this page stopped waiting. The checks may still be running; reload later.',
};
const FINDING_VERDICTS = ['outdated', 'answer_differs', 'ambiguous'];

/** Checks the questions of an exam against its provider's documentation: pick questions, see what the check found. */
export default function ChecksTab({ exam, onExamChange }) {
  const { user } = useAuth();
  const exams = useFetch(api.allExams, []);
  const mine = useMemo(
    () => (exams.data ?? []).filter(item => user.is_admin || user.maintained_exams?.includes(item.slug)),
    [exams.data, user],
  );
  const provider = (exams.data ?? []).find(item => item.slug === exam)?.provider;
  const [version, setVersion] = useState(0);
  const [show, setShow] = useState('unchecked');
  const [page, setPage] = useState(1);
  const [picked, setPicked] = useState(() => new Set());
  const [live, setLive] = useState(null);
  const [run, setRun] = useState(null);
  const [isAsking, setIsAsking] = useState(false);
  const loaded = useFetch(() => (exam ? api.examChecks(exam) : Promise.resolve(null)), [exam, version]);
  const list = useFetch(
    () => (exam ? api.examCheckQuestions(exam, { show, page }) : Promise.resolve(null)),
    [exam, show, page, version],
  );
  useEffect(() => {
    setLive(null);
    setRun(null);
    setPicked(new Set());
    setPage(1);
  }, [exam, show]);
  useEffect(() => setLive(null), [loaded.data]);
  const data = live ?? loaded.data;
  const pageCount = Math.max(1, Math.ceil((list.data?.count ?? 0) / DEFAULT_PAGE_SIZE));
  useClampedPage({ page, pageCount, isLoaded: Boolean(list.data), goTo: setPage });
  const findingCount = FINDING_VERDICTS.reduce((sum, verdict) => sum + (data?.summary?.[verdict] ?? 0), 0);
  const allNumbers = list.data?.all_numbers ?? [];
  const isAllPicked = allNumbers.length > 0 && allNumbers.every(number => picked.has(number));

  const toggle = number =>
    setPicked(current => {
      const next = new Set(current);
      if (next.has(number)) next.delete(number);
      else next.add(number);
      return next;
    });
  const start = useAction({ label: 'Queuing the checks' }, async () => {
    const { queued, since } = await api.checkExam(exam, [...picked]);
    setRun(queued > 0 ? startRun(queued, since) : { status: 'done', queued: 0 });
    setPicked(new Set());
  });
  usePollWhile(
    run?.status === 'running',
    async () => {
      const next = await api.examChecks(exam, run.since);
      setLive(next);
      const following = nextRun(run, next);
      setRun(following);
      if (following.status !== 'running') setVersion(current => current + 1);
    },
    EXAM_POLL_MS,
  );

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
              <Segmented
                label="Show questions"
                value={show}
                onChange={setShow}
                options={[
                  ['unchecked', `Not checked (${data.pending})`],
                  ['findings', `Needs a look (${findingCount})`],
                  ['all', 'All'],
                ]}
              />
              {user.is_admin && (
                <div className="check-actions">
                  <label className="check-select-all">
                    <input
                      type="checkbox"
                      checked={isAllPicked}
                      disabled={allNumbers.length === 0}
                      onChange={() => setPicked(isAllPicked ? new Set() : new Set(allNumbers))}
                    />
                    {(list.data?.count ?? 0) > allNumbers.length
                      ? `Select the first ${allNumbers.length} of ${list.data.count}`
                      : `Select all (${allNumbers.length})`}
                  </label>
                  <button
                    type="button"
                    className="button button-primary"
                    onClick={() => setIsAsking(true)}
                    disabled={picked.size === 0 || start.isBusy || run?.status === 'running'}
                  >
                    <Icon name="verify" />
                    Check selected ({picked.size})
                  </button>
                </div>
              )}
              {run?.status === 'running' && (
                <p className="hint" role="status">
                  Checking {run.queued} questions, {Math.min(run.key, run.queued)} done…
                </p>
              )}
              {run && run.status !== 'running' && (
                <p className="hint" role="status">
                  {run.queued === 0 ? 'Nothing to check.' : STOPPED[run.status]}
                </p>
              )}
              <Status isLoading={list.isLoading && !list.data} error={list.error} />
              {list.data && list.data.results.length === 0 && <p className="message">No questions here.</p>}
              <ul className="check-list">
                {(list.data?.results ?? []).map(row => (
                  <li key={row.number} className="check-row">
                    {user.is_admin && (
                      <input
                        type="checkbox"
                        className="check-pick"
                        aria-label={`Select question ${row.number}`}
                        checked={picked.has(row.number)}
                        onChange={() => toggle(row.number)}
                      />
                    )}
                    <div className="check-row-body">
                      <div className="check-row-head">
                        <Link to={`/${provider}/${exam}/questions/${exam}.${row.number}/edit?review=1`}>
                          Question #{row.number}
                        </Link>
                        <span className="chip">{row.question.type}</span>
                      </div>
                      <p className="check-excerpt">{excerpt(row.question.stem)}</p>
                      {row.check && <CheckResult check={row.check} isStale={row.check.stale} />}
                      <PreviousVersion question={row.question} onRestored={() => setVersion(current => current + 1)} />
                    </div>
                  </li>
                ))}
              </ul>
              {pageCount > 1 && <Pagination page={page} pageCount={pageCount} onChange={setPage} />}
            </>
          )}
        </>
      )}
      {isAsking && (
        <ConfirmDialog
          title="Check questions?"
          message={`${picked.size} selected questions are sent to the model, about 3 at a time. This costs model time.`}
          confirmLabel="Start checking"
          onConfirm={start.run}
          onClose={() => setIsAsking(false)}
        />
      )}
    </section>
  );
}
