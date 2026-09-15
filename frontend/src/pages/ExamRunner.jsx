import { useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { api } from '../api.js';
import FilterMenu from '../components/FilterMenu.jsx';
import Pagination from '../components/Pagination.jsx';
import QuestionCard from '../components/QuestionCard.jsx';
import RetiredChip from '../components/RetiredChip.jsx';
import Status from '../components/Status.jsx';
import useFetch from '../hooks/useFetch.js';

const PAGE_SIZES = [1, 5, 10, 25, 50];
const CONTEXT_LABELS = { case_study: 'Case studies', scenario: 'Scenarios', none: 'Standalone questions' };

function filterGroups(exam) {
  const groups = [];
  if (exam.topics.length > 1) {
    groups.push({
      key: 'topic',
      title: 'Areas',
      unit: 'areas',
      options: exam.topics.map(topic => ({ value: topic.name, label: topic.name || 'No area', count: topic.count })),
    });
  }
  const contexts = exam.contexts.filter(context => context.count > 0);
  if (contexts.length > 1) {
    groups.push({
      key: 'context',
      title: 'Question type',
      unit: 'types',
      options: contexts.map(context => ({ value: context.kind, label: CONTEXT_LABELS[context.kind], count: context.count })),
    });
  }
  return groups;
}

export default function ExamRunner() {
  const { providerSlug, examSlug } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const page = Number(searchParams.get('page')) || 1;
  const pageSize = Number(searchParams.get('size')) || 25;
  const filters = { topic: searchParams.getAll('topic'), context: searchParams.getAll('context') };
  const filterKey = searchParams.toString();
  const [isRevealedByDefault, setIsRevealedByDefault] = useState(false);
  const exam = useFetch(() => api.exam(examSlug), [examSlug]);
  const questions = useFetch(() => api.questions(examSlug, page, pageSize, filters), [examSlug, filterKey]);
  const total = questions.data?.count ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  const firstShown = total ? (page - 1) * pageSize + 1 : 0;
  const lastShown = Math.min(page * pageSize, total);

  function goTo(nextPage, nextSize = pageSize, nextFilters = filters) {
    const params = new URLSearchParams({ page: nextPage, size: nextSize });
    for (const [key, values] of Object.entries(nextFilters)) for (const value of values) params.append(key, value);
    setSearchParams(params);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  const pagination = <Pagination page={page} pageCount={pageCount} onChange={goTo} />;

  return (
    <>
      <nav className="breadcrumbs">
        <Link to="/">Providers</Link> / <Link to={`/${providerSlug}`} className="capitalize">{providerSlug}</Link> / {exam.data?.code ?? examSlug}
      </nav>
      <Status isLoading={exam.isLoading && !exam.data} error={exam.error} />
      {exam.data && (
        <section className="exam-header">
          <div>
            <span className="exam-code">{exam.data.code}</span>
            <h1>{exam.data.title}</h1>
          </div>
          <div className="exam-meta">
            <RetiredChip isRetired={exam.data.is_retired} />
            <span className="chip">{exam.data.question_count} questions</span>
          </div>
        </section>
      )}
      <div className="runner-controls">
        <div className="toolbar">
          <label className="field">
            Questions per page
            <select value={pageSize} onChange={event => goTo(1, Number(event.target.value))}>
              {PAGE_SIZES.map(size => <option key={size} value={size}>{size}</option>)}
            </select>
          </label>
          {exam.data && filterGroups(exam.data).length > 0 && (
            <FilterMenu
              groups={filterGroups(exam.data)}
              selected={filters}
              onChange={(key, values) => goTo(1, pageSize, { ...filters, [key]: values })}
            />
          )}
          <label className="switch">
            <input type="checkbox" checked={isRevealedByDefault} onChange={event => setIsRevealedByDefault(event.target.checked)} />
            <span className="switch-track" aria-hidden="true" />
            Show solutions immediately
          </label>
        </div>
        {questions.data && (
          <div className="list-summary">
            <span>Page {page} of {pageCount} · Questions {firstShown}–{lastShown} of {total}</span>
            {pagination}
          </div>
        )}
      </div>
      <Status isLoading={questions.isLoading && !questions.data} error={questions.error} />
      {questions.data && (
        <div className={`question-list ${questions.isLoading ? 'is-loading' : ''}`}>
          {questions.data.results.map(question => (
            <QuestionCard key={`${question.number}-${isRevealedByDefault}`} question={question} isRevealedByDefault={isRevealedByDefault} />
          ))}
          <div className="list-summary list-summary-bottom">
            <button type="button" className="button button-text" onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}>Back to top</button>
            {pagination}
          </div>
        </div>
      )}
    </>
  );
}
