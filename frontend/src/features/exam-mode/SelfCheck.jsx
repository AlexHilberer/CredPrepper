import { useState } from 'react';
import ContextPanel from '../../domain/question/ContextPanel.jsx';
import RichText from '../../shared/ui/RichText.jsx';
import Icon from '../../shared/ui/Icon.jsx';

function RevealCard({ question, grade, onGrade }) {
  const [isRevealed, setIsRevealed] = useState(false);
  return (
    <article className="question-card">
      <header className="question-header">
        <span className="question-number">Question {question.number}</span>
        <span className="chip">1 point</span>
      </header>
      {question.panel && <ContextPanel panel={question.panel} />}
      <RichText markdown={question.stem} className="question-stem" />
      {isRevealed ? (
        <>
          <div className="answer-box">
            <h3>Answer</h3>
            <RichText markdown={question.answer_text} />
          </div>
          <div className="question-actions">
            <span>Were you right?</span>
            <button
              type="button"
              className={`button ${grade === true ? 'button-primary' : 'button-text'}`}
              aria-pressed={grade === true}
              onClick={() => onGrade(true)}
            >
              I was right
            </button>
            <button
              type="button"
              className={`button ${grade === false ? 'button-primary' : 'button-text'}`}
              aria-pressed={grade === false}
              onClick={() => onGrade(false)}
            >
              I was wrong
            </button>
          </div>
        </>
      ) : (
        <div className="question-actions">
          <button type="button" className="button button-primary" onClick={() => setIsRevealed(true)}>
            <Icon name="eye" />
            Show solution
          </button>
        </div>
      )}
    </article>
  );
}

export default function SelfCheck({ questions, grades, onGrade, onDone }) {
  const reveals = questions.filter(question => question.type === 'answer_reveal');
  const isComplete = reveals.every(question => typeof grades[question.number] === 'boolean');
  return (
    <>
      <h1>Check your own answers</h1>
      <p className="editor-intro">
        The exam is over and the clock has stopped. Think about each question once more, look at the solution, and say
        honestly whether you were right. Each one is worth a point.
      </p>
      <div className="question-list">
        {reveals.map(question => (
          <RevealCard
            key={question.number}
            question={question}
            grade={grades[question.number]}
            onGrade={value => onGrade(question.number, value)}
          />
        ))}
      </div>
      <div className="exam-actions">
        <button type="button" className="button button-primary" disabled={!isComplete} onClick={onDone}>
          Show my results
        </button>
        {!isComplete && (
          <span className="hint">
            {reveals.filter(question => typeof grades[question.number] !== 'boolean').length} still to grade
          </span>
        )}
      </div>
    </>
  );
}
