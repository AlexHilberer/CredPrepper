import { useState } from 'react';
import { analytics } from '../../analytics.js';
import { Link, useSearchParams } from 'react-router-dom';
import { api } from '../../api.js';
import { useAuth } from '../../auth.jsx';
import useAction from '../../hooks/useAction.js';
import useClampedPage from '../../hooks/useClampedPage.js';
import useFetch from '../../hooks/useFetch.js';
import { canCommit, commitLabel, FILTERS, filterCounts, needsApproval } from '../../importStatus.js';
import { parsePage } from '../../pagination.js';
import ErrorNote from '../ErrorNote.jsx';
import Pagination from '../Pagination.jsx';
import Status from '../Status.jsx';
import Tabs, { tabPanelProps } from '../Tabs.jsx';
import CandidateCard from './CandidateCard.jsx';
import CandidateEditDialog from './CandidateEditDialog.jsx';
import ExamChangeDialog from './ExamChangeDialog.jsx';

const PAGE_SIZE = 10;

/** Step 4: decide per question, then add the accepted ones. */
export default function ImportReview({ job, reloadJob }) {
  const { user, refreshUser } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const filter = FILTERS.find(item => item.id === searchParams.get('filter'))?.id ?? 'all';
  const page = parsePage(searchParams.get('page'));
  const items = useFetch(() => api.importItems(job.id, { filter, page, pageSize: PAGE_SIZE }), [job.id, filter, page, job.counts]);
  const exam = useFetch(() => (job.exam ? api.exam(job.exam) : Promise.resolve(null)), [job.exam]);
  const [editing, setEditing] = useState(null);
  const [isChangingExam, setIsChangingExam] = useState(false);
  const areas = exam.data ? exam.data.areas.filter(area => area.id !== 'none') : (job.new_exam?.areas ?? []).map((name, position) => ({ id: position + 1, name }));
  const counts = filterCounts(job.counts);
  const pageCount = Math.max(1, Math.ceil((items.data?.count ?? 0) / PAGE_SIZE));
  const isDone = job.status === 'done';
  const examCode = job.exam ?? job.new_exam?.code;
  const show = (nextFilter, nextPage = 1) => setSearchParams({ filter: nextFilter, page: String(nextPage) });
  const changed = () => { reloadJob(); items.reload(); };
  const decide = useAction(async (item, decision) => { await api.decideImportItem(job.id, item.index, decision); changed(); });
  const bulk = useAction(async action => { await api.bulkImport(job.id, action); changed(); });
  const commit = useAction(async () => { const result = await api.commitImport(job.id); analytics.trackEvent('import_committed', { added: result.added?.length ?? 0 }); refreshUser(); changed(); });
  const isBlockedByApproval = needsApproval(job) && !user.is_admin;
  const busy = decide.isBusy || bulk.isBusy || commit.isBusy;

  useClampedPage({ page, pageCount, isLoaded: Boolean(items.data), goTo: next => show(filter, next) });

  return (
    <div className="import-review">
      <Tabs
        idPrefix="import"
        label="Filter the questions"
        tabs={FILTERS.map(item => ({ id: item.id, label: `${item.label} (${counts[item.id]})` }))}
        activeId={filter}
        onChange={id => show(id)}
      />
      <div {...tabPanelProps('import', filter)}>
        {!isDone && (
          <div className="toolbar">
            <button type="button" className="button" disabled={busy || counts.clean === 0} onClick={() => bulk.run('accept_clean')}>Add all clean ({counts.clean})</button>
            <button type="button" className="button button-text" disabled={busy || counts.duplicate === 0} onClick={() => bulk.run('discard_duplicates')}>Discard very likely duplicates</button>
            {user.is_admin && <button type="button" className="button button-text" disabled={busy} onClick={() => setIsChangingExam(true)}>Change exam or provider</button>}
          </div>
        )}
        <ErrorNote error={decide.error ?? bulk.error ?? commit.error} />
        <Status fetch={items} />
        {items.data?.count === 0 && <p className="message">Nothing here.</p>}
        <div className={`question-list ${items.isLoading ? 'is-loading' : ''}`}>
          {items.data?.results.map(item => <CandidateCard key={item.index} item={item} thresholds={items.data.thresholds} isBusy={busy || isDone} onDecide={decide.run} onEdit={setEditing} />)}
        </div>
        {items.data?.count > 0 && <Pagination page={page} pageCount={pageCount} onChange={next => { show(filter, next); window.scrollTo({ top: 0, behavior: 'smooth' }); }} />}
      </div>
      {editing && <CandidateEditDialog job={job} item={editing} areas={areas} onSaved={changed} onClose={() => setEditing(null)} />}
      {isChangingExam && <ExamChangeDialog job={job} onSaved={changed} onClose={() => setIsChangingExam(false)} />}
      <div className="import-commit-bar">
        {isDone
          ? <p>Done. <Link to={`/review?kind=unverified&exam=${job.exam}`}>Open the questions to verify</Link></p>
          : (
            <>
              <button type="button" className="button button-primary" disabled={busy || !canCommit(job.counts) || isBlockedByApproval} onClick={commit.run}>
                {commit.isBusy ? 'Adding…' : commitLabel(job.counts, examCode)}
              </button>
              {isBlockedByApproval && <span className="hint">An admin has to approve the new exam {examCode}{job.new_exam?.provider_name ? ` and the new provider ${job.new_exam.provider_name}` : ''}; ask one to open this import.</span>}
              {needsApproval(job) && user.is_admin && <span className="hint">This creates the exam {examCode}{job.new_exam?.provider_name ? ` and the new provider ${job.new_exam.provider_name}` : ''} with the areas from the file.</span>}
            </>
          )}
      </div>
    </div>
  );
}
