import { useState } from 'react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { api } from '../api.js';
import Pagination from '../components/Pagination.jsx';
import QuestionCard from '../components/QuestionCard.jsx';
import Status from '../components/Status.jsx';
import { useAuth } from '../auth.jsx';
import useFetch from '../hooks/useFetch.js';

const PAGE_SIZE = 10;

export default function Review() {
  const [searchParams, setSearchParams] = useSearchParams();
  const exam = searchParams.get('exam') ?? '';
  const page = Number(searchParams.get('page')) || 1;
  const [version, setVersion] = useState(0);
  const { refreshUser } = useAuth();
  const [notice, setNotice] = useState(useLocation().state?.notice ?? null);
  const review = useFetch(() => api.review({ exam, page }), [exam, page, version]);
  const total = review.data?.exams.reduce((sum, item) => sum + item.count, 0) ?? 0;
  const pageCount = Math.max(1, Math.ceil((review.data?.count ?? 0) / PAGE_SIZE));

  function show(nextExam, nextPage = 1) {
    setSearchParams({ ...(nextExam ? { exam: nextExam } : {}), page: String(nextPage) });
  }

  async function verify(question) {
    await api.verifyQuestion(question.id);
    setNotice(`Question #${question.number} of ${question.exam_code} verified.`);
    setVersion(current => current + 1);
    refreshUser();
  }

  return (
    <>
      <h1 className="page-title">Review</h1>
      <p className="editor-intro">Unverified questions of the exams you maintain, oldest first.</p>
      {notice && <p className="notice" role="status">{notice}</p>}
      <Status isLoading={review.isLoading && !review.data} error={review.error} />
      {review.data && (
        <>
          <div className="toolbar">
            <label className="field">
              Exam
              <select value={exam} onChange={event => show(event.target.value)}>
                <option value="">All exams ({total})</option>
                {review.data.exams.map(item => <option key={item.slug} value={item.slug}>{item.code} ({item.count})</option>)}
              </select>
            </label>
            {review.data.count > 0 && <Pagination page={page} pageCount={pageCount} onChange={nextPage => show(exam, nextPage)} />}
          </div>
          {review.data.count === 0 && <p className="message">Nothing left to review.</p>}
          <div className={`question-list ${review.isLoading ? 'is-loading' : ''}`}>
            {review.data.results.map(question => (
              <div key={question.id} className="review-item">
                <div className="review-bar">
                  <Link to={`/${question.provider_slug}/${question.exam_slug}`} className="exam-code">{question.exam_code}</Link>
                  <button type="button" className="button button-primary" onClick={() => verify(question)}>Verify</button>
                </div>
                <QuestionCard
                  question={question}
                  isRevealedByDefault
                  editUrl={`/${question.provider_slug}/${question.exam_slug}/questions/${question.id}/edit?review=1`}
                  onDeleted={() => { setNotice(`Question #${question.number} of ${question.exam_code} deleted.`); setVersion(current => current + 1); refreshUser(); }}
                />
              </div>
            ))}
          </div>
        </>
      )}
    </>
  );
}
