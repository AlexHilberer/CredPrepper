import { useState } from 'react';
import { Link } from 'react-router-dom';
import QuestionCheck from '../../domain/check/QuestionCheck.jsx';
import CheckResult from '../../domain/check/CheckResult.jsx';
import { excerpt, verdictChipClass, verdictLabel } from '../../domain/check/checks.js';
import QuestionCard from '../../domain/question/QuestionCard.jsx';
import QuestionWithSource from '../../domain/question/QuestionWithSource.jsx';
import { typeLabel } from '../../domain/question/questionTypes.js';
import useFetch from '../../shared/hooks/useFetch.js';
import { api } from '../../shared/lib/api.js';
import Icon from '../../shared/ui/Icon.jsx';
import { editUrl, rowQuestion } from './browse.js';
import ProblemList from './ProblemList.jsx';

function OpenProblems({ question, problemActions }) {
  const hasNoArea = question.problems.some(problem => problem.id === 'no_area' && !problem.accepted);
  const areas = useFetch(() => (hasNoArea ? api.examAreas(question.exam_slug) : Promise.resolve(null)), [hasNoArea]);
  return (
    <ProblemList
      question={question}
      areas={areas.data?.areas ?? []}
      isBusy={problemActions.isBusy}
      onSetArea={problemActions.setArea}
      onAccept={problemActions.accept}
    />
  );
}

/**
 * One question of the Questions tab: its text and chips while closed; opened, the whole question with its
 * source pages, check, earlier version, problems and the actions the question's flags allow.
 * `isPicked` is null for people who cannot select questions.
 */
export default function ReviewQuestionItem({
  result,
  isPicked = null,
  onPick,
  problemActions,
  onVerify,
  onRestored,
  onRetireChange,
  onDeleting,
  onDeleteFailed,
  onDeleted,
}) {
  const [isOpen, setIsOpen] = useState(false);
  const question = rowQuestion(result);
  const { check } = result;
  const openProblems = question.problems.filter(problem => !problem.accepted);
  return (
    <li className="review-row">
      {isPicked !== null && (
        <label className="review-pick">
          <input
            type="checkbox"
            aria-label={`Select question ${question.number} of ${question.exam_code}`}
            checked={isPicked}
            onChange={onPick}
          />
        </label>
      )}
      <div className="review-row-body">
        <button type="button" className="check-title" aria-expanded={isOpen} onClick={() => setIsOpen(open => !open)}>
          <span className="check-excerpt">{excerpt(question.stem, 200) || `Question ${question.number}`}</span>
        </button>
        <div className="review-row-head">
          <Link to={`/${question.provider_slug}/${question.exam_slug}`} className="exam-code">
            {question.exam_code}
          </Link>
          <span className="chip">#{question.number}</span>
          <span className="chip">{typeLabel(question)}</span>
          {question.area && <span className="chip">{question.area}</span>}
          {question.retired && <span className="chip chip-warning">Retired</span>}
          {question.status && (
            <span className={`chip ${question.status === 'Verified' ? 'chip-success' : 'chip-danger'}`}>
              {question.status}
            </span>
          )}
          {openProblems.map(problem => (
            <span key={problem.id} className="chip chip-danger">
              {problem.label}
            </span>
          ))}
          {check && <span className={verdictChipClass(check.verdict)}>{verdictLabel(check.verdict)}</span>}
          {question.previous && <span className="chip chip-warning">Changed by the verifier</span>}
          {question.can_verify && question.status !== 'Verified' && !question.retired && (
            <button type="button" className="button button-primary review-verify" onClick={() => onVerify(question)}>
              <Icon name="verify" />
              Verify
            </button>
          )}
        </div>
        {isOpen && (
          <div className="review-row-open">
            {question.problems.length > 0 && <OpenProblems question={question} problemActions={problemActions} />}
            {isPicked !== null ? (
              <QuestionCheck questionId={question.id} />
            ) : (
              check && <CheckResult check={check} isStale={check.stale} />
            )}
            <QuestionWithSource question={question} onRestored={onRestored}>
              <QuestionCard
                question={question}
                isRevealedByDefault
                isExplanationOpen
                editUrl={editUrl(result)}
                onRetireChange={onRetireChange}
                onDeleting={onDeleting}
                onDeleteFailed={onDeleteFailed}
                onDeleted={onDeleted}
              />
            </QuestionWithSource>
          </div>
        )}
      </div>
    </li>
  );
}
