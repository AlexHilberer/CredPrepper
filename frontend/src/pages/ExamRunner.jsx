import { useEffect, useRef, useState } from 'react';
import { useLocation, useParams } from 'react-router-dom';
import { api } from '../api.js';
import { analytics } from '../analytics.js';
import Breadcrumbs from '../components/Breadcrumbs.jsx';
import ExportDialog from '../components/ExportDialog.jsx';
import FlagDialog from '../components/FlagDialog.jsx';
import FilterMenu from '../components/FilterMenu.jsx';
import Pagination from '../components/Pagination.jsx';
import QuestionCard from '../components/QuestionCard.jsx';
import Status from '../components/Status.jsx';
import Switch from '../components/Switch.jsx';
import { filterGroups, knownSelection } from '../filterGroups.js';
import useClampedPage from '../hooks/useClampedPage.js';
import useFetch from '../hooks/useFetch.js';
import useRunnerParams from '../hooks/useRunnerParams.js';
import { withId, withoutId } from '../optimistic.js';
import { PAGE_SIZES } from '../pagination.js';
import { shuffleQuestion } from '../shuffleOptions.js';
import Icon from '../components/Icon.jsx';

export default function ExamRunner() {
  const { providerSlug, examSlug } = useParams();
  const { page, pageSize, filters: urlFilters, isVerifiedOnly, retired, random, goTo, preferences } = useRunnerParams();
  const savedAnswers = useRef({});
  const [hidden, setHidden] = useState(() => new Set());
  const [flagging, setFlagging] = useState(null);
  const [isRevealedByDefault, setIsRevealedByDefault] = useState(preferences.reveal_solutions);
  const [isExportOpen, setIsExportOpen] = useState(false);
  const notice = useLocation().state?.notice;
  const exam = useFetch(() => api.exam(examSlug, { verifiedOnly: isVerifiedOnly }), [examSlug, isVerifiedOnly]);
  const groups = exam.data ? filterGroups(exam.data) : null;
  const filters = groups ? { area: [], context: [], ...knownSelection(groups, urlFilters) } : urlFilters;
  const questions = useFetch(
    () => api.questions(examSlug, page, pageSize, filters, isVerifiedOnly, retired, random),
    [examSlug, page, pageSize, JSON.stringify(filters), isVerifiedOnly, retired, random],
  );
  const isRestoring = preferences.track_progress && !random;
  const answers = useFetch(() => (isRestoring ? api.progressAnswers(examSlug) : Promise.resolve({})), [examSlug, isRestoring]);
  if (answers.data) savedAnswers.current = { ...answers.data, ...savedAnswers.current };
  const myFlags = useFetch(() => api.myFlags({ exam: examSlug }), [examSlug]);
  useEffect(() => setHidden(new Set()), [questions.data]);
  const total = Math.max(0, (questions.data?.count ?? 0) - hidden.size);
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  const firstShown = total ? (page - 1) * pageSize + 1 : 0;
  const lastShown = Math.min(page * pageSize, total);

  useEffect(() => {
    if (groups && JSON.stringify(filters) !== JSON.stringify(urlFilters)) goTo({ filters }, { replace: true, scroll: false });
  }, [exam.data, JSON.stringify(urlFilters)]);

  useClampedPage({ page, pageCount, isLoaded: Boolean(questions.data), goTo: nextPage => goTo({ page: nextPage }, { replace: true, scroll: false }) });

  function saveProgress(question, result, response) {
    if (!random) savedAnswers.current[question.number] = response;
    api.saveProgress(examSlug, question.number, result, random ? null : response).catch(error => console.warn('Progress was not saved', error));
  }

  const pagination = <Pagination page={page} pageCount={pageCount} onChange={nextPage => goTo({ page: nextPage })} />;

  return (
    <>
      <Breadcrumbs providerSlug={providerSlug} examSlug={examSlug} examCode={exam.data?.code} current="questions" />
      {notice && <p className="notice" role="status">{notice}</p>}
      <Status fetch={exam} />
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
            <select value={pageSize} onChange={event => goTo({ page: 1, size: Number(event.target.value) })}>
              {PAGE_SIZES.map(size => <option key={size} value={size}>{size}</option>)}
            </select>
          </label>
          {groups?.length > 0 && (
            <FilterMenu groups={groups} selected={filters} onChange={(key, values) => goTo({ page: 1, filters: { ...filters, [key]: values } })} />
          )}
          {exam.data && (exam.data.retired_count > 0 || retired !== 'hide') && (
            <label className="field">
              Retired questions
              <select value={retired} onChange={event => goTo({ page: 1, retired: event.target.value })}>
                <option value="hide">Hide</option>
                <option value="show">Show with the rest ({exam.data.retired_count})</option>
                <option value="only">Only retired ({exam.data.retired_count})</option>
              </select>
            </label>
          )}
          <Switch checked={Boolean(random)} onChange={isOn => { if (isOn) analytics.trackEvent('random_practice_started'); goTo({ page: 1, random: isOn ? String(Math.floor(Math.random() * 1e9)) : '' }); }}>Random order</Switch>
          {random && <button type="button" className="button button-text" onClick={() => goTo({ page: 1, random: String(Math.floor(Math.random() * 1e9)) })}>Shuffle again</button>}
          <Switch checked={isVerifiedOnly} onChange={verifiedOnly => goTo({ page: 1, verifiedOnly })}>Verified only</Switch>
          <Switch checked={isRevealedByDefault} onChange={setIsRevealedByDefault}>Show solutions immediately</Switch>
          <button type="button" className="button button-text toolbar-export" onClick={() => setIsExportOpen(true)}><Icon name="download" />Export PDF</button>
        </div>
        {questions.data && (
          <div className="list-summary">
            <span>Page {page} of {pageCount} · Questions {firstShown}–{lastShown} of {total}</span>
            {pagination}
          </div>
        )}
      </div>
      <Status fetch={myFlags} />
      {flagging && (
        <FlagDialog question={flagging} onClose={() => setFlagging(null)} onFlagged={() => { setFlagging(null); myFlags.reload(); }} />
      )}
      {isExportOpen && exam.data && (
        <ExportDialog exam={exam.data} onClose={() => setIsExportOpen(false)} />
      )}
      <Status fetch={questions} />
      <Status fetch={answers} />
      {questions.data && (answers.data || answers.error) && (
        <div className={`question-list ${questions.isLoading ? 'is-loading' : ''}`}>
          {questions.data.results.filter(source => !hidden.has(source.id)).map(source => {
            const question = random ? shuffleQuestion(source, random) : source;
            return (
            <QuestionCard
              key={question.id}
              question={question}
              initialResponse={random ? undefined : savedAnswers.current[question.number]}
              isRevealedByDefault={isRevealedByDefault}
              editUrl={`/${providerSlug}/${examSlug}/questions/${question.id}/edit`}
              onDeleting={() => setHidden(previous => withId(previous, question.id))}
              onDeleteFailed={() => setHidden(previous => withoutId(previous, question.id))}
              onDeleted={() => { exam.reload(); questions.reload(); }}
              onChecked={preferences.track_progress ? saveProgress : undefined}
              myFlags={myFlags.data?.results.filter(flag => flag.number === question.number)}
              onFlag={() => setFlagging(question)}
            />
            );
          })}
          <div className="list-summary list-summary-bottom">
            <button type="button" className="button button-text" onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}><Icon name="arrow-up" />Back to top</button>
            {pagination}
          </div>
        </div>
      )}
    </>
  );
}
