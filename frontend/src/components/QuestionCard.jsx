import { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { api } from '../api.js';
import ContextPanel from './ContextPanel.jsx';
import RichText from './RichText.jsx';
import AnswerReveal from './questions/AnswerReveal.jsx';
import DragDrop from './questions/DragDrop.jsx';
import Dropdown from './questions/Dropdown.jsx';
import MultipleChoice from './questions/MultipleChoice.jsx';
import Statements from './questions/Statements.jsx';
import { emptyResponse, gradeQuestion, isAnswered } from '../grading.js';
import { TYPE_LABELS } from '../questionTypes.js';

const RENDERERS = {
  multiple_choice: MultipleChoice,
  dropdown: Dropdown,
  drag_drop: DragDrop,
  statements: Statements,
  answer_reveal: AnswerReveal,
};

function provenance(question) {
  const parts = question.created_by ? [`added by ${question.created_by}`] : [];
  if (question.status === 'Verified') {
    parts.push(question.verified_by
      ? `verified by ${question.verified_by} on ${new Date(question.verified_at).toLocaleDateString()}`
      : 'verified at import');
  }
  return parts.join(' · ');
}

export default function QuestionCard({ question, isRevealedByDefault, editUrl, onDeleted, onChecked }) {
  const location = useLocation();
  const [response, setResponse] = useState(() => emptyResponse(question));
  const [isRevealed, setIsRevealed] = useState(isRevealedByDefault);
  const Renderer = RENDERERS[question.type];
  const hasAnswer = isAnswered(question, response);
  const result = isRevealed && hasAnswer ? gradeQuestion(question, response) : null;
  const isSingleChoice = question.type === 'multiple_choice' && question.payload.answers.length === 1;
  const repair = question.flags.source_choice_repair;

  useEffect(() => {
    if (result && onChecked) onChecked(question, result);
  }, [result?.correct, result?.total]);

  function handleChange(next) {
    setResponse(next);
    if (isSingleChoice) setIsRevealed(true);
  }

  async function handleDelete() {
    if (!window.confirm(`Delete question ${question.number}? This cannot be undone.`)) return;
    await api.deleteQuestion(question.id);
    onDeleted(question);
  }

  function reset() {
    setResponse(emptyResponse(question));
    setIsRevealed(false);
  }

  return (
    <article className="question-card">
      <header className="question-header">
        <span className="question-number">Question {question.number}</span>
        <span className="chip">{TYPE_LABELS[question.type]}</span>
        {question.area && <span className="chip chip-muted" title={question.area}>{question.area}</span>}
        {question.status && <span className={`chip ${question.status === 'Verified' ? 'chip-success' : 'chip-danger'}`}>{question.status}</span>}
        <span className="question-header-end">
          {provenance(question) && <span className="provenance">{provenance(question)}</span>}
          {editUrl && question.can_edit && <Link to={editUrl} state={{ from: location.pathname + location.search }} className="card-action">Edit</Link>}
          {onDeleted && question.can_delete && <button type="button" className="card-action is-danger" onClick={handleDelete}>Delete</button>}
        </span>
      </header>
      {question.panel && <ContextPanel panel={question.panel} />}
      {repair && (
        <p className="note">The source combined choices {repair.merged_label} and {repair.restored_label}; they are shown separately here.</p>
      )}
      <RichText markdown={question.stem} className="question-stem" />
      <Renderer question={question} response={response} onChange={handleChange} isRevealed={isRevealed} />
      <div className="question-actions">
        {isRevealed ? (
          <button type="button" className="button button-text" onClick={reset}>Try again</button>
        ) : (
          <>
            {question.type !== 'answer_reveal' && (
              <button type="button" className="button button-primary" disabled={!hasAnswer} onClick={() => setIsRevealed(true)}>Check answer</button>
            )}
            <button type="button" className="button button-text" onClick={() => setIsRevealed(true)}>Show solution</button>
          </>
        )}
        {result && (
          <span className={`result ${result.correct === result.total ? 'is-correct' : 'is-wrong'}`} role="status">
            {result.correct === result.total ? '✓ Correct' : `✗ ${result.correct} of ${result.total} correct`}
          </span>
        )}
      </div>
      {isRevealed && (
        <section className="explanation">
          <h3>Explanation</h3>
          {question.flags.source_explanation_missing || !question.explanation
            ? <p>No explanation was provided for this question.</p>
            : <RichText markdown={question.explanation} />}
        </section>
      )}
    </article>
  );
}
