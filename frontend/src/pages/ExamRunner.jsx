import { useState } from 'react';
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom';
import { api } from '../api.js';
import ExportDialog from '../components/ExportDialog.jsx';
import FlagDialog from '../components/FlagDialog.jsx';
import FilterMenu from '../components/FilterMenu.jsx';
import Pagination from '../components/Pagination.jsx';
import QuestionCard from '../components/QuestionCard.jsx';
import Status from '../components/Status.jsx';
import { useAuth } from '../auth.jsx';
import useFetch from '../hooks/useFetch.js';
import { runnerSettings } from '../preferences.js';
import { CONTEXT_LABELS } from '../questionTypes.js';

const PAGE_SIZES = [1, 5, 10, 25, 50];

function filterGroups(exam) {
  const groups = [];
  if (exam.areas.length > 1) {
    groups.push({
      key: 'area',
      title: 'Areas',
      unit: 'areas',
      options: exam.areas.map(area => ({ value: String(area.id), label: area.name || 'No area', count: area.count })),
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
  const { preferences } = useAuth().user;
  const { page, pageSize, isVerifiedOnly } = runnerSettings(searchParams, preferences);
  const filters = { area: searchParams.getAll('area'), context: searchParams.getAll('context') };
  const retiredParam = searchParams.get('retired');
  const retired = ['show', 'only'].includes(retiredParam) ? retiredParam : 'hide';
  const filterKey = searchParams.toString();
  const [flagging, setFlagging] = useState(null);
  const [isRevealedByDefault, setIsRevealedByDefault] = useState(preferences.reveal_solutions);
  const [version, setVersion] = useState(0);
  const [isExportOpen, setIsExportOpen] = useState(false);
  const notice = useLocation().state?.notice;
  const exam = useFetch(() => api.exam(examSlug, { verifiedOnly: isVerifiedOnly }), [examSlug, isVerifiedOnly, version]);
  const questions = useFetch(() => api.questions(examSlug, page, pageSize, filters, isVerifiedOnly, retired), [examSlug, filterKey, version]);
  const myFlags = useFetch(() => api.myFlags({ exam: examSlug }), [examSlug, version]);
  const total = questions.data?.count ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  const firstShown = total ? (page - 1) * pageSize + 1 : 0;
  const lastShown = Math.min(page * pageSize, total);

  function saveProgress(question, result) {
    api.saveProgress(examSlug, question.number, result).catch(error => console.error('Progress was not saved', error));
  }

  function goTo(nextPage, nextSize = pageSize, nextFilters = filters, nextVerifiedOnly = isVerifiedOnly, nextRetired = retired) {
    const params = new URLSearchParams({ page: nextPage, size: nextSize });
    for (const [key, values] of Object.entries(nextFilters)) for (const value of values) params.append(key, value);
    if (nextVerifiedOnly !== preferences.verified_only) params.set('verified', nextVerifiedOnly ? '1' : '0');
    if (nextRetired !== 'hide') params.set('retired', nextRetired);
    setSearchParams(params);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  const pagination = <Pagination page={page} pageCount={pageCount} onChange={goTo} />;

  return (
    <>
      <nav className="breadcrumbs">
        <Link to="/">Providers</Link> / <Link to={`/${providerSlug}`} className="capitalize">{providerSlug}</Link> / <Link to={`/${providerSlug}/${examSlug}`}>{exam.data?.code ?? examSlug}</Link> / questions
      </nav>
      {notice && <p className="notice" role="status">{notice}</p>}
      <Status isLoading={exam.isLoading && !exam.data} error={exam.error} />
      {exam.data && (
        <section className="exam-header">
          <div>
            <span className="exam-code">{exam.data.code}</span>
            <h1>{exam.data.title}</h1>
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
          {exam.data && (exam.data.retired_count > 0 || retired !== 'hide') && (
            <label className="field">
              Retired questions
              <select value={retired} onChange={event => goTo(1, pageSize, filters, isVerifiedOnly, event.target.value)}>
                <option value="hide">Hide</option>
                <option value="show">Show with the rest ({exam.data.retired_count})</option>
                <option value="only">Only retired ({exam.data.retired_count})</option>
              </select>
            </label>
          )}
          <label className="switch">
            <input type="checkbox" checked={isVerifiedOnly} onChange={event => goTo(1, pageSize, filters, event.target.checked)} />
            <span className="switch-track" aria-hidden="true" />
            Verified only
          </label>
          <label className="switch">
            <input type="checkbox" checked={isRevealedByDefault} onChange={event => setIsRevealedByDefault(event.target.checked)} />
            <span className="switch-track" aria-hidden="true" />
            Show solutions immediately
          </label>
          <button type="button" className="button button-text toolbar-export" onClick={() => setIsExportOpen(true)}>Export PDF</button>
        </div>
        {questions.data && (
          <div className="list-summary">
            <span>Page {page} of {pageCount} · Questions {firstShown}–{lastShown} of {total}</span>
            {pagination}
          </div>
        )}
      </div>
      {flagging && (
        <FlagDialog question={flagging} onClose={() => setFlagging(null)} onFlagged={() => { setFlagging(null); setVersion(current => current + 1); }} />
      )}
      {isExportOpen && exam.data && (
        <ExportDialog exam={exam.data} onClose={() => setIsExportOpen(false)} />
      )}
      <Status isLoading={questions.isLoading && !questions.data} error={questions.error} />
      {questions.data && (
        <div className={`question-list ${questions.isLoading ? 'is-loading' : ''}`}>
          {questions.data.results.map(question => (
            <QuestionCard
              key={`${question.id}-${isRevealedByDefault}`}
              question={question}
              isRevealedByDefault={isRevealedByDefault}
              editUrl={`/${providerSlug}/${examSlug}/questions/${question.id}/edit`}
              onDeleted={() => setVersion(current => current + 1)}
              onChecked={preferences.track_progress ? saveProgress : undefined}
              myFlags={myFlags.data?.results.filter(flag => flag.number === question.number)}
              onFlag={() => setFlagging(question)}
              onRetireChange={() => setVersion(current => current + 1)}
            />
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
