import { answerState } from '../../domain/exam/examMode.js';
import { emptyResponse } from '../../domain/question/grading.js';

export default function QuestionNav({ questions, responses, locked, reachable, current, onGo }) {
  return (
    <nav className="exam-nav" aria-label="Questions">
      {questions.map((question, index) => {
        const state = answerState(
          question,
          responses[question.number] ?? emptyResponse(question),
          locked.includes(question.number),
        );
        return (
          <button
            key={question.number}
            type="button"
            className={[
              'exam-nav-item',
              index === current && 'is-current',
              state === 'answered' && 'is-done',
              state === 'locked' && 'is-locked',
            ]
              .filter(Boolean)
              .join(' ')}
            aria-current={index === current ? 'step' : undefined}
            disabled={!reachable.has(index)}
            onClick={() => onGo(index)}
            aria-label={`Question ${index + 1}${state === 'answered' ? ', answered' : state === 'locked' ? ', locked' : ''}`}
          >
            {index + 1}
          </button>
        );
      })}
    </nav>
  );
}
