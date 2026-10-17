import { useEffect, useState } from 'react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { api } from '../api.js';
import FlagReview from '../components/FlagReview.jsx';
import Pagination from '../components/Pagination.jsx';
import ProblemList from '../components/ProblemList.jsx';
import QuestionCard from '../components/QuestionCard.jsx';
import Status from '../components/Status.jsx';
import { useAuth } from '../auth.jsx';
import useFetch from '../hooks/useFetch.js';

const PAGE_SIZE = 10;
const PROBLEM_LABELS = { no_area: 'No area', reveal_only: 'Reveal only' };
const KINDS = [
  { id: 'unverified', label: 'To verify', intro: 'Unverified questions of the exams you maintain, oldest first.', empty: 'Nothing left to verify.' },
  { id: 'problems', label: 'Problems', intro: 'Questions that need a look: pick an area, rewrite a reveal-only answer as text, or accept the problem as it is.', empty: 'No open problems.' },
  { id: 'flags', label: 'Flags', intro: 'Questions users flagged as retired or wrong. Accept or deny each flag; a denial needs an explanation the user will see.', empty: 'No open flags.' },
  { id: 'retired', label: 'Retired', intro: 'Questions that are retired: inactive for users, but not deleted. Reactivate one if it is valid again.', empty: 'No retired questions.' },
];

export default function Review() {
  const [searchParams, setSearchParams] = useSearchParams();
  const kind = KINDS.find(item => item.id === searchParams.get('kind'))?.id ?? 'unverified';
  const exam = searchParams.get('exam') ?? '';
  const problem = kind === 'problems' ? (searchParams.get('problem') ?? '') : '';
  const page = Number(searchParams.get('page')) || 1;
  const [version, setVersion] = useState(0);
  const { refreshUser } = useAuth();
  const [notice, setNotice] = useState(useLocation().state?.notice ?? null);
  const review = useFetch(() => api.review({ kind, exam, problem, page }), [kind, exam, problem, page, version]);
  const total = review.data?.exams.reduce((sum, item) => sum + item.count, 0) ?? 0;
  const pageCount = Math.max(1, Math.ceil((review.data?.count ?? 0) / PAGE_SIZE));
  const current = KINDS.find(item => item.id === kind);
  const areasOf = slug => review.data.exams.find(item => item.slug === slug)?.areas ?? [];

  const isExamEmpty = kind !== 'flags' && Boolean(exam) && Boolean(review.data) && !review.data.exams.some(item => item.slug === exam);
  const isProblemEmpty = Boolean(problem) && Boolean(review.data) && !review.data.problem_kinds[problem];

  useEffect(() => {
    if (isProblemEmpty) setSearchParams({ kind }, { replace: true });
    else if (isExamEmpty) setSearchParams({ kind, ...(problem ? { problem } : {}) }, { replace: true });
  }, [isExamEmpty, isProblemEmpty, kind, problem]);

  function show(next) {
    const chosen = { exam, problem, ...next };
    const params = { kind: next.kind ?? kind, ...(chosen.exam ? { exam: chosen.exam } : {}), ...(next.kind ? {} : chosen.problem ? { problem: chosen.problem } : {}), page: String(next.page ?? 1) };
    setSearchParams(params);
  }

  async function verify(question) {
    await api.verifyQuestion(question.id);
    setNotice(`Question #${question.number} of ${question.exam_code} verified.`);
    setVersion(count => count + 1);
    refreshUser();
  }

  async function setArea(question, areaId) {
    await api.setQuestionArea(question.exam_slug, question.number, areaId);
    setNotice(`Question #${question.number} of ${question.exam_code} now has an area.`);
    setVersion(count => count + 1);
  }

  async function accept(question, problem, isAccepted) {
    await api.acceptProblem(question.id, problem, isAccepted);
    setNotice(`${isAccepted ? 'Accepted' : 'Reopened'}: ${question.problems.find(item => item.id === problem).label.toLowerCase()} on question #${question.number} of ${question.exam_code}.`);
    setVersion(count => count + 1);
  }

  return (
    <>
      <h1 className="page-title">Review</h1>
      <div className="segmented review-tabs" role="tablist" aria-label="What to review">
        {KINDS.map(item => (
          <button key={item.id} type="button" role="tab" aria-selected={item.id === kind} className={item.id === kind ? 'is-active' : ''} onClick={() => show({ kind: item.id, exam: '' })}>
            {item.label}{review.data ? ` (${review.data.kinds[item.id]})` : ''}
          </button>
        ))}
      </div>
      <p className="editor-intro">{current.intro}</p>
      {notice && <p className="notice" role="status">{notice}</p>}
      <Status isLoading={review.isLoading && !review.data} error={review.error} />
      {kind === 'flags' && <FlagReview exam={exam} onExamChange={next => show({ exam: next })} onChanged={() => setVersion(count => count + 1)} />}
      {kind !== 'flags' && review.data && (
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
                  {kind === 'unverified' && <button type="button" className="button button-primary" onClick={() => verify(question)}>Verify</button>}
                </div>
                {question.problems.length > 0 && <ProblemList question={question} areas={areasOf(question.exam_slug)} onSetArea={setArea} onAccept={accept} />}
                <QuestionCard
                  question={question}
                  isRevealedByDefault
                  editUrl={`/${question.provider_slug}/${question.exam_slug}/questions/${question.id}/edit?review=1`}
                  onRetireChange={() => { setNotice(`Question #${question.number} of ${question.exam_code} ${question.retired ? 'reactivated' : 'retired'}.`); setVersion(count => count + 1); refreshUser(); }}
                  onDeleted={() => { setNotice(`Question #${question.number} of ${question.exam_code} deleted.`); setVersion(count => count + 1); refreshUser(); }}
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
    </>
  );
}
