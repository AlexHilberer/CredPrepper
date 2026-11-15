import { useEffect, useMemo, useState } from 'react';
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
import CheckRow from './CheckRow.jsx';
import ExamPicker from './ExamPicker.jsx';
import usePollWhile from '../../domain/check/usePollWhile.js';
import {
  EXAM_POLL_MS,
  nextRun,
  startRun,
  summaryRows,
  verdictChipClass,
  verdictLabel,
} from '../../domain/check/checks.js';

const STOPPED = {
  done: 'Finished.',
  stalled: 'Nothing changed for a while, so this page stopped waiting. The checks may still be running; reload later.',
};
const FINDING_VERDICTS = ['outdated', 'answer_differs', 'ambiguous'];

/** Checks questions against their provider's documentation: search, pick questions, see what the check found. */
export default function ChecksTab({ exam, onExamChange }) {
  const { user } = useAuth();
  const exams = useFetch(api.allExams, []);
  const mine = useMemo(
    () => (exams.data ?? []).filter(item => user.is_admin || user.maintained_exams?.includes(item.slug)),
    [exams.data, user],
  );
  const [version, setVersion] = useState(0);
  const [show, setShow] = useState('unchecked');
  const [page, setPage] = useState(1);
  const [searchText, setSearchText] = useState('');
  const [query, setQuery] = useState('');
  const [picked, setPicked] = useState(() => new Set());
  const [run, setRun] = useState(null);
  const [isAsking, setIsAsking] = useState(false);
  const summary = useFetch(() => (exam ? api.examChecks(exam) : Promise.resolve(null)), [exam, version]);
  const list = useFetch(() => api.checkQuestions({ exam, q: query, show, page }), [exam, query, show, page, version]);
  useEffect(() => {
    setRun(null);
    setPicked(new Set());
    setPage(1);
  }, [exam, show, query]);
  const data = summary.data;
  const pageCount = Math.max(1, Math.ceil((list.data?.count ?? 0) / DEFAULT_PAGE_SIZE));
  useClampedPage({ page, pageCount, isLoaded: Boolean(list.data), goTo: setPage });
  const findingCount = FINDING_VERDICTS.reduce((sum, verdict) => sum + (data?.summary?.[verdict] ?? 0), 0);
  const allIds = list.data?.all_ids ?? [];
  const isAllPicked = allIds.length > 0 && allIds.every(id => picked.has(id));
  const isCapped = (list.data?.count ?? 0) > allIds.length;

  const toggle = id =>
    setPicked(current => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  const start = useAction({ label: 'Queuing the checks' }, async () => {
    const ids = [...picked];
    const { queued, since } = await api.checkSelected(ids);
    setRun(queued > 0 ? { ...startRun(queued, since), ids } : { status: 'done', queued: 0 });
    setPicked(new Set());
  });
  usePollWhile(
    run?.status === 'running',
    async () => {
      const progress = await api.checkProgress(run.ids, run.since);
      const following = nextRun(run, progress);
      setRun(following);
      if (following.status !== 'running') setVersion(current => current + 1);
    },
    EXAM_POLL_MS,
  );

  return (
    <section className="checks-tab">
      <div className="toolbar">
        <ExamPicker
          exams={mine}
          exam={exam}
          onChange={onExamChange}
          searchLabel="Search exams for checks"
          emptyLabel="All exams"
        />
      </div>
      <form
        className="toolbar"
        role="search"
        onSubmit={event => {
          event.preventDefault();
          setQuery(searchText.trim());
        }}
      >
        <input
          className="search"
          type="search"
          placeholder="Search the question text"
          aria-label="Search the question text"
          value={searchText}
          onChange={event => {
            setSearchText(event.target.value);
            if (!event.target.value.trim()) setQuery('');
          }}
        />
        <button type="submit" className="button button-secondary">
          Search
        </button>
      </form>
      <Status fetch={exams} />
      {mine.length === 0 && exams.data && <p className="message">You do not maintain any exam.</p>}
      {exam && <Status isLoading={summary.isLoading && !data} error={summary.error} />}
      {!exam && <p className="hint">Questions of all the exams you maintain that can be checked.</p>}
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
            </>
          )}
        </>
      )}
      <Segmented
        label="Show questions"
        value={show}
        onChange={setShow}
        options={[
          ['unchecked', data ? `Not checked (${data.pending})` : 'Not checked'],
          ['findings', data ? `Needs a look (${findingCount})` : 'Needs a look'],
          ['all', 'All'],
        ]}
      />
      {user.is_admin && (
        <div className="check-actions">
          <label className="check-select-all">
            <input
              type="checkbox"
              checked={isAllPicked}
              disabled={allIds.length === 0}
              onChange={() => setPicked(isAllPicked ? new Set() : new Set(allIds))}
            />
            {isCapped ? `Select the first ${allIds.length} of ${list.data.count}` : `Select all (${allIds.length})`}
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
          <CheckRow
            key={row.id}
            row={row}
            isAdmin={user.is_admin}
            isPicked={picked.has(row.id)}
            onPick={() => toggle(row.id)}
            showExam={!exam}
            onRestored={() => setVersion(current => current + 1)}
          />
        ))}
      </ul>
      {pageCount > 1 && <Pagination page={page} pageCount={pageCount} onChange={setPage} />}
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
