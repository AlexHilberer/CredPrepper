import { useEffect, useState } from 'react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { api } from '../api.js';
import Pagination from '../components/Pagination.jsx';
import QuestionCard from '../components/QuestionCard.jsx';
import Status from '../components/Status.jsx';
import { useAuth } from '../auth.jsx';
import useFetch from '../hooks/useFetch.js';

const PAGE_SIZE = 10;
const KINDS = [
  { id: 'unverified', label: 'To verify', intro: 'Unverified questions of the exams you maintain, oldest first.', empty: 'Nothing left to verify.' },
  { id: 'problems', label: 'Problems', intro: 'Questions that need fixing. Pick an area for a question without one, or edit the question.', empty: 'No problems found.' },
];

function AreaPicker({ question, areas, onSet }) {
  const [areaId, setAreaId] = useState('');
  return (
    <span className="area-picker">
      <select value={areaId} onChange={event => setAreaId(event.target.value)} aria-label={`Area for question ${question.number}`}>
        <option value="">Choose an area…</option>
        {areas.map(area => <option key={area.id} value={area.id}>{area.name}</option>)}
      </select>
      <button type="button" className="button button-primary" disabled={!areaId} onClick={() => onSet(question, Number(areaId))}>Set area</button>
    </span>
  );
}

export default function Review() {
  const [searchParams, setSearchParams] = useSearchParams();
  const kind = KINDS.find(item => item.id === searchParams.get('kind'))?.id ?? 'unverified';
  const exam = searchParams.get('exam') ?? '';
  const page = Number(searchParams.get('page')) || 1;
  const [version, setVersion] = useState(0);
  const { refreshUser } = useAuth();
  const [notice, setNotice] = useState(useLocation().state?.notice ?? null);
  const review = useFetch(() => api.review({ kind, exam, page }), [kind, exam, page, version]);
  const total = review.data?.exams.reduce((sum, item) => sum + item.count, 0) ?? 0;
  const pageCount = Math.max(1, Math.ceil((review.data?.count ?? 0) / PAGE_SIZE));
  const current = KINDS.find(item => item.id === kind);
  const areasOf = slug => review.data.exams.find(item => item.slug === slug)?.areas ?? [];

  const isFilterEmpty = Boolean(exam) && Boolean(review.data) && !review.data.exams.some(item => item.slug === exam);

  useEffect(() => {
    if (isFilterEmpty) setSearchParams({ kind }, { replace: true });
  }, [isFilterEmpty, kind]);

  function show(next) {
    const params = { kind: next.kind ?? kind, ...(('exam' in next ? next.exam : exam) ? { exam: 'exam' in next ? next.exam : exam } : {}), page: String(next.page ?? 1) };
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
      {review.data && (
        <>
          <div className="toolbar">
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
                    {question.problems.map(problem => <span key={problem.id} className="chip chip-danger">{problem.label}</span>)}
                  </span>
                  {kind === 'unverified' && <button type="button" className="button button-primary" onClick={() => verify(question)}>Verify</button>}
                  {question.problems.some(problem => problem.id === 'no_area') && <AreaPicker question={question} areas={areasOf(question.exam_slug)} onSet={setArea} />}
                </div>
                <QuestionCard
                  question={question}
                  isRevealedByDefault
                  editUrl={`/${question.provider_slug}/${question.exam_slug}/questions/${question.id}/edit?review=1`}
                  onDeleted={() => { setNotice(`Question #${question.number} of ${question.exam_code} deleted.`); setVersion(count => count + 1); refreshUser(); }}
                />
              </div>
            ))}
          </div>
        </>
      )}
    </>
  );
}
