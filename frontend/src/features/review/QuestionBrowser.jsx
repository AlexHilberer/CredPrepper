import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api } from '../../shared/lib/api.js';
import { useAuth } from '../../shared/session/auth.jsx';
import useAction from '../../shared/hooks/useAction.js';
import useClampedPage from '../../shared/hooks/useClampedPage.js';
import useFetch from '../../shared/hooks/useFetch.js';
import { optimistically, withId, withoutId } from '../../shared/lib/optimistic.js';
import { parsePage } from '../../shared/lib/pagination.js';
import ExamPicker from './ExamPicker.jsx';
import Icon from '../../shared/ui/Icon.jsx';
import Pagination from '../../shared/ui/Pagination.jsx';
import QuestionCheck from '../../domain/check/QuestionCheck.jsx';
import QuestionCard from '../../domain/question/QuestionCard.jsx';
import QuestionWithSource from '../../domain/question/QuestionWithSource.jsx';
import Status from '../../shared/ui/Status.jsx';

const PAGE_SIZE = 10;

/**
 * Every question of one exam (retired ones too), found by number or by words of its text, for the
 * people who maintain it.
 */
export default function QuestionBrowser({ exam, onExamChange, onChanged }) {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const query = searchParams.get('q') ?? '';
  const page = parsePage(searchParams.get('page'));
  const [text, setText] = useState(query);
  const [hidden, setHidden] = useState(() => new Set());
  const exams = useFetch(api.allExams, []);
  const mine = useMemo(
    () => (exams.data ?? []).filter(item => user.is_admin || user.maintained_exams?.includes(item.slug)),
    [exams.data, user],
  );
  const found = useFetch(
    () => (exam ? api.searchQuestions(exam, { text: query, page, pageSize: PAGE_SIZE }) : Promise.resolve(null)),
    [exam, query, page],
  );
  const provider = (exams.data ?? []).find(item => item.slug === exam)?.provider;
  const pageCount = Math.max(1, Math.ceil((found.data?.count ?? 0) / PAGE_SIZE));

  const update = (changes, options) =>
    setSearchParams(previous => {
      const next = new URLSearchParams(previous);
      Object.entries({ page: 1, ...changes }).forEach(([key, value]) =>
        value && value !== 1 ? next.set(key, String(value)) : next.delete(key),
      );
      return next;
    }, options);
  useEffect(() => setText(query), [query]);
  useEffect(() => {
    if (text.trim() === query) return undefined;
    const timer = setTimeout(() => update({ q: text.trim() }), 300);
    return () => clearTimeout(timer);
  }, [text]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => setHidden(new Set()), [found.data]);
  useClampedPage({
    page,
    pageCount,
    isLoaded: Boolean(found.data),
    goTo: next => update({ page: next }, { replace: true }),
  });

  const hide = id => setHidden(previous => withId(previous, id));
  const restore = id => {
    setHidden(previous => withoutId(previous, id));
    found.reload();
  };
  const verify = useAction({ label: 'Verifying the question', success: 'Question verified.' }, async question => {
    await api.verifyQuestion(question.id, question.version);
    found.reload();
    onChanged();
  });
  const shown = (found.data?.results ?? []).filter(question => !hidden.has(question.id));

  return (
    <section className="question-browser">
      <div className="toolbar">
        <ExamPicker
          exams={mine}
          exam={exam}
          onChange={next => {
            setText('');
            onExamChange(next);
          }}
          searchLabel="Search exams for questions"
        />
        {exam && (
          <input
            className="search"
            type="search"
            placeholder="Search the question text or number"
            value={text}
            onChange={event => setText(event.target.value)}
            aria-label="Search the question text or number"
          />
        )}
        {found.data?.count > 0 && (
          <Pagination page={page} pageCount={pageCount} onChange={next => update({ page: next })} />
        )}
      </div>
      <Status fetch={exams} />
      {exam && <Status isLoading={found.isLoading && !found.data} error={found.error} />}
      {!exam && exams.data && mine.length === 0 && <p className="message">You do not maintain any exam.</p>}
      {!exam && mine.length > 0 && <p className="message">Choose an exam to see its questions.</p>}
      {found.data && (
        <p className="hint" role="status">
          {found.data.count === 0
            ? 'No question matches.'
            : `${found.data.count} ${found.data.count === 1 ? 'question' : 'questions'}${query ? ` matching “${query}”` : ''}`}
        </p>
      )}
      <div className={`question-list ${found.isLoading ? 'is-loading' : ''}`}>
        {shown.map(question => (
          <div key={question.id} className="review-item">
            {question.can_verify && question.status !== 'Verified' && (
              <div className="review-bar">
                <button type="button" className="button button-primary" onClick={() => verify.run(question)}>
                  <Icon name="verify" />
                  Verify
                </button>
              </div>
            )}
            <QuestionCheck questionId={question.id} />
            <QuestionWithSource
              question={question}
              onRestored={() => {
                found.reload();
                onChanged();
              }}
            >
              <QuestionCard
                question={question}
                isRevealedByDefault
                isExplanationOpen
                editUrl={`/${provider}/${exam}/questions/${question.id}/edit?review=1`}
                onRetireChange={() => {
                  found.reload();
                  onChanged();
                }}
                onDeleting={() => hide(question.id)}
                onDeleteFailed={() => restore(question.id)}
                onDeleted={onChanged}
              />
            </QuestionWithSource>
          </div>
        ))}
      </div>
      {found.data?.count > PAGE_SIZE && (
        <div className="list-summary list-summary-bottom">
          <button
            type="button"
            className="button button-text"
            onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
          >
            <Icon name="arrow-up" />
            Back to top
          </button>
          <Pagination
            page={page}
            pageCount={pageCount}
            onChange={next => {
              update({ page: next });
              window.scrollTo({ top: 0, behavior: 'smooth' });
            }}
          />
        </div>
      )}
    </section>
  );
}
