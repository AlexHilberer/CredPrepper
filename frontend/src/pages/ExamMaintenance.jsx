import { useEffect, useState } from 'react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { api } from '../api.js';
import FlagReview from '../components/FlagReview.jsx';
import PanelsManager from '../components/panels/PanelsManager.jsx';
import Pagination from '../components/Pagination.jsx';
import ProblemList from '../components/ProblemList.jsx';
import QuestionCard from '../components/QuestionCard.jsx';
import Status from '../components/Status.jsx';
import Tabs, { tabPanelProps } from '../components/Tabs.jsx';
import { useAuth } from '../auth.jsx';
import useAction from '../hooks/useAction.js';
import useClampedPage from '../hooks/useClampedPage.js';
import useFetch from '../hooks/useFetch.js';
import useProblemActions from '../hooks/useProblemActions.js';
import { parsePage } from '../pagination.js';
import Icon from '../components/Icon.jsx';
import PageTitle from '../components/PageTitle.jsx';

const PAGE_SIZE = 10;
const PROBLEM_LABELS = { no_area: 'No area', reveal_only: 'Reveal only' };
const STATES = [['open', 'Open'], ['accepted', 'Accepted'], ['all', 'Open and accepted']];
const KINDS = [
  { id: 'unverified', label: 'To verify', intro: 'Unverified questions of the exams you maintain, oldest first.', empty: 'Nothing left to verify.' },
  { id: 'problems', label: 'Problems', intro: 'Questions that need a look: pick an area, rewrite a reveal-only answer as text, or accept the problem as it is.', empty: 'No open problems.' },
  { id: 'flags', label: 'Flags', intro: 'Questions users flagged as retired or wrong. Accept or deny each flag; a denial needs an explanation the user will see.', empty: 'No open flags.' },
  { id: 'cases', label: 'Cases & scenarios', intro: 'The case studies and scenarios of the exams you maintain. Correct a title or text; the questions that use one stay linked to it.', empty: '' },
  { id: 'retired', label: 'Retired', intro: 'Questions that are retired: inactive for users, but not deleted. Reactivate one if it is valid again.', empty: 'No retired questions.' },
];

export default function ExamMaintenance() {
  const [searchParams, setSearchParams] = useSearchParams();
  const kind = KINDS.find(item => item.id === searchParams.get('kind'))?.id ?? 'unverified';
  const exam = searchParams.get('exam') ?? '';
  const problem = kind === 'problems' ? (searchParams.get('problem') ?? '') : '';
  const state = kind === 'problems' && STATES.some(([id]) => id === searchParams.get('state')) ? searchParams.get('state') : 'open';
  const page = parsePage(searchParams.get('page'));
  const isCases = kind === 'cases';
  const { refreshUser } = useAuth();
  const [notice, setNotice] = useState(useLocation().state?.notice ?? null);
  // the cases tab has no question list of its own, so the counts of the other tabs come from the cheap flags request
  const review = useFetch(() => api.review({ kind: isCases ? 'flags' : kind, exam: isCases ? '' : exam, problem, state, page: isCases ? 1 : page }), [kind, exam, problem, state, page]);
  const total = review.data?.exams.reduce((sum, item) => sum + item.count, 0) ?? 0;
  const pageCount = Math.max(1, Math.ceil((review.data?.count ?? 0) / PAGE_SIZE));
  const current = KINDS.find(item => item.id === kind);
  const areasOf = slug => review.data.exams.find(item => item.slug === slug)?.areas ?? [];

  const changed = (text, { updatesCounts = false } = {}) => {
    setNotice(text);
    review.reload();
    if (updatesCounts) refreshUser();
  };
  const problemActions = useProblemActions(text => changed(text));
  const verify = useAction({ label: 'Verifying the question', success: 'Question verified.' }, async question => {
    await api.verifyQuestion(question.id, question.version);
    changed(`Question #${question.number} of ${question.exam_code} verified.`, { updatesCounts: true });
  });

  const isExamEmpty = kind !== 'flags' && !isCases && Boolean(exam) && Boolean(review.data) && !review.data.exams.some(item => item.slug === exam);
  const isProblemEmpty = Boolean(problem) && Boolean(review.data) && !review.data.problem_kinds[problem];

  useEffect(() => {
    const keepState = state !== 'open' ? { state } : {};
    if (isProblemEmpty) setSearchParams({ kind, ...(exam ? { exam } : {}), ...keepState }, { replace: true });
    else if (isExamEmpty) setSearchParams({ kind, ...(problem ? { problem } : {}), ...keepState }, { replace: true });
  }, [isExamEmpty, isProblemEmpty, kind, problem]);

  function show(next, options) {
    const chosen = { exam, problem, state, ...next };
    const params = { kind: next.kind ?? kind, ...(chosen.exam ? { exam: chosen.exam } : {}), ...(next.kind ? {} : chosen.problem ? { problem: chosen.problem } : {}), ...(!next.kind && kind === 'problems' && chosen.state !== 'open' ? { state: chosen.state } : {}), page: String(next.page ?? 1) };
    setSearchParams(params, options);
  }

  useClampedPage({ page, pageCount, isLoaded: kind !== 'flags' && !isCases && Boolean(review.data), goTo: next => show({ page: next }, { replace: true }) });
  const tabLabel = item => `${item.label}${review.data && item.id !== 'cases' ? ` (${review.data.kinds[item.id]})` : ''}`;

  return (
    <>
      <PageTitle>Exam maintenance</PageTitle>
      <Tabs
        idPrefix="review"
        label="What to maintain"
        tabs={KINDS.map(item => ({ id: item.id, label: tabLabel(item) }))}
        activeId={kind}
        onChange={id => show({ kind: id, exam: '' })}
      />
      <div {...tabPanelProps('review', kind)}>
        <p className="editor-intro">{current.intro}</p>
        {notice && <p className="notice" role="status">{notice}</p>}
        <Status isLoading={review.isLoading && !review.data} error={kind === 'flags' || isCases ? null : review.error} />
        
        {isCases && <PanelsManager exam={exam} onExamChange={next => show({ exam: next })} />}
        {kind === 'flags' && <FlagReview exam={exam} onExamChange={next => show({ exam: next })} onChanged={review.reload} />}
        {kind !== 'flags' && !isCases && review.data && (
          <>
            <div className="toolbar">
              {kind === 'problems' && (
                <label className="field">
                  Problem
                  <select value={problem} onChange={event => show({ problem: event.target.value })}>
                    <option value="">All problems</option>
                    {Object.entries(PROBLEM_LABELS).map(([id, label]) => <option key={id} value={id}>{label} ({review.data.problem_kinds[id] ?? 0})</option>)}
                  </select>
                </label>
              )}
              {kind === 'problems' && (
                <label className="field">
                  Show
                  <select value={state} onChange={event => show({ state: event.target.value })}>
                    {STATES.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
                  </select>
                </label>
              )}
              <label className="field">
                Exam
                <select value={exam} onChange={event => show({ exam: event.target.value })}>
                  <option value="">All exams ({total})</option>
                  {review.data.exams.map(item => <option key={item.slug} value={item.slug}>{item.code} ({item.count})</option>)}
                </select>
              </label>
              {review.data.count > 0 && <Pagination page={page} pageCount={pageCount} onChange={nextPage => show({ page: nextPage })} />}
            </div>
            {review.data.count === 0 && <p className="message">{current.empty}</p>}
            <div className={`question-list ${review.isLoading ? 'is-loading' : ''}`}>
              {review.data.results.map(question => (
                <div key={question.id} className="review-item">
                  <div className="review-bar">
                    <span className="review-labels">
                      <Link to={`/${question.provider_slug}/${question.exam_slug}`} className="exam-code">{question.exam_code}</Link>
                    </span>
                    {kind === 'unverified' && <button type="button" className="button button-primary" disabled={verify.isBusy} onClick={() => verify.run(question)}><Icon name="verify" />Verify</button>}
                  </div>
                  {question.problems.length > 0 && <ProblemList question={question} areas={areasOf(question.exam_slug)} isBusy={problemActions.isBusy} onSetArea={problemActions.setArea} onAccept={problemActions.accept} />}
                  <QuestionCard
                    question={question}
                    isRevealedByDefault
                    isExplanationOpen
                    editUrl={`/${question.provider_slug}/${question.exam_slug}/questions/${question.id}/edit?review=1`}
                    onRetireChange={() => changed(`Question #${question.number} of ${question.exam_code} ${question.retired ? 'reactivated' : 'retired'}.`, { updatesCounts: true })}
                    onDeleted={() => changed(`Question #${question.number} of ${question.exam_code} deleted.`, { updatesCounts: true })}
                  />
                </div>
              ))}
            </div>
            {review.data.count > 0 && (
              <div className="list-summary list-summary-bottom">
                <button type="button" className="button button-text" onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}>Back to top</button>
                <Pagination page={page} pageCount={pageCount} onChange={nextPage => { show({ page: nextPage }); window.scrollTo({ top: 0, behavior: 'smooth' }); }} />
              </div>
            )}
          </>
        )}
      </div>
    </>
  );
}
