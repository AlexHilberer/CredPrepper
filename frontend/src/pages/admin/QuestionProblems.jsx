import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api } from '../../api.js';
import Pagination from '../../components/Pagination.jsx';
import ProblemList from '../../components/ProblemList.jsx';
import QuestionPreviewDialog from '../../components/QuestionPreviewDialog.jsx';
import Status from '../../components/Status.jsx';
import useFetch from '../../hooks/useFetch.js';
import { TYPE_LABELS } from '../../questionTypes.js';
import { preview } from '../../textPreview.js';

const PAGE_SIZE = 10;
const PROBLEMS = [['', 'All problems'], ['no_area', 'No area'], ['reveal_only', 'Reveal only']];
const STATES = [['all', 'Open and accepted'], ['open', 'Open'], ['accepted', 'Accepted']];

export default function QuestionProblems() {
  const [searchParams, setSearchParams] = useSearchParams();
  const exam = searchParams.get('exam') ?? '';
  const problem = searchParams.get('problem') ?? '';
  const state = searchParams.get('state') ?? 'all';
  const page = Number(searchParams.get('page')) || 1;
  const [version, setVersion] = useState(0);
  const [notice, setNotice] = useState(null);
  const [previewing, setPreviewing] = useState(null);
  const list = useFetch(() => api.adminProblems({ exam, problem, state, page }), [exam, problem, state, page, version]);
  const pageCount = Math.max(1, Math.ceil((list.data?.count ?? 0) / PAGE_SIZE));
  const areasOf = slug => list.data.exams.find(item => item.slug === slug)?.areas ?? [];

  function show(changes) {
    const next = { tab: 'questions', exam, problem, state, ...changes };
    const params = Object.fromEntries(Object.entries({ ...next, page: String(changes.page ?? 1) }).filter(([key, value]) => value && !(key === 'state' && value === 'all') && !(key === 'page' && value === '1')));
    setSearchParams(params);
  }

  async function setArea(question, areaId) {
    await api.setQuestionArea(question.exam_slug, question.number, areaId);
    setNotice(`Question #${question.number} of ${question.exam_code} now has an area.`);
    setVersion(count => count + 1);
  }

  async function accept(question, problemId, isAccepted) {
    await api.acceptProblem(question.id, problemId, isAccepted);
    setNotice(`${isAccepted ? 'Accepted' : 'Reopened'} on question #${question.number} of ${question.exam_code}.`);
    setVersion(count => count + 1);
  }

  return (
    <section className="exam-panel admin-card">
      <h2 className="panel-title">Questions with problems</h2>
      <p className="hint">Find questions by problem and by whether a reviewer accepted it, to look at them again.</p>
      <div className="toolbar">
        <label className="field">
          Exam
          <select value={exam} onChange={event => show({ exam: event.target.value })}>
            <option value="">All exams</option>
            {list.data?.exams.map(item => <option key={item.slug} value={item.slug}>{item.code} ({item.count})</option>)}
            {exam && !list.data?.exams.some(item => item.slug === exam) && <option value={exam}>{exam}</option>}
          </select>
        </label>
        <label className="field">
          Problem
          <select value={problem} onChange={event => show({ problem: event.target.value })}>
            {PROBLEMS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="field">
          State
          <select value={state} onChange={event => show({ state: event.target.value })}>
            {STATES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        {list.data?.count > 0 && <Pagination page={page} pageCount={pageCount} onChange={nextPage => show({ page: nextPage })} />}
      </div>
      {notice && <p className="notice" role="status">{notice}</p>}
      <Status isLoading={list.isLoading && !list.data} error={list.error} />
      {list.data && (
        list.data.count === 0 ? <p className="message">No questions match.</p> : (
          <table className="data-table problem-table">
            <thead><tr><th>Question</th><th>Problems</th><th /></tr></thead>
            <tbody>
              {list.data.results.map(question => (
                <tr key={question.id}>
                  <td>
                    <Link to={`/${question.provider_slug}/${question.exam_slug}`} className="exam-code">{question.exam_code}</Link> #{question.number}
                    <span className="hint"> · {TYPE_LABELS[question.type]}</span>
                    <div className="problem-preview">{preview(question.stem)}</div>
                  </td>
                  <td><ProblemList question={question} areas={areasOf(question.exam_slug)} onSetArea={setArea} onAccept={accept} /></td>
                  <td className="catalog-actions">
                    <button type="button" className="card-action" onClick={() => setPreviewing(question)}>Preview</button>
                    <Link to={`/${question.provider_slug}/${question.exam_slug}/questions/${question.id}/edit?review=1`} className="card-action">Edit</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )
      )}
      {previewing && (
        <QuestionPreviewDialog question={previewing} title={`${previewing.exam_code} #${previewing.number}`} onClose={() => setPreviewing(null)}>
          <Link to={`/${previewing.provider_slug}/${previewing.exam_slug}/questions/${previewing.id}/edit?review=1`} className="button button-primary">Edit this question</Link>
        </QuestionPreviewDialog>
      )}
    </section>
  );
}
