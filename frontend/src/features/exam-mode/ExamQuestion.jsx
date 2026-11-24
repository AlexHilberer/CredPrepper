import ContextPanel from '../../domain/question/ContextPanel.jsx';
import RichText from '../../shared/ui/RichText.jsx';
import { RENDERERS } from '../../domain/question/renderers/renderers.js';
import { maxPoints } from '../../domain/exam/examMode.js';
import { TYPE_LABELS } from '../../domain/question/questionTypes.js';
import TagControl from '../../domain/study/TagControl.jsx';

export default function ExamQuestion({ question, response, onChange, index, total, study, isUnseen = false }) {
  const Renderer = RENDERERS[question.type];
  const points = maxPoints(question);
  return (
    <article className="question-card">
      <header className="question-header">
        <span className="question-number">
          Question {index + 1} of {total}
        </span>
        <span className="chip">{TYPE_LABELS[question.type]}</span>
        <span className="chip">
          {points} {points === 1 ? 'point' : 'points'}
        </span>
        {isUnseen && (
          <span className="chip chip-primary" title="You have not answered this question in any mode yet">
            Not seen
          </span>
        )}
        {study && <TagControl study={study} canTag={false} />}
      </header>
      {question.panel && <ContextPanel panel={question.panel} />}
      <RichText markdown={question.stem} className="question-stem" />
      {question.type === 'answer_reveal' ? (
        <p className="hint">
          Work out your answer. After the exam you will see the solution and say whether you were right.
        </p>
      ) : (
        <Renderer question={question} response={response} onChange={onChange} isRevealed={false} />
      )}
    </article>
  );
}
