import { isAnswered } from '../../grading.js';

export default function QuestionNav({ questions, responses, current, onGo }) {
  return (
    <nav className="exam-nav" aria-label="Questions">
      {questions.map((question, index) => {
        const isDone = question.type !== 'answer_reveal' && isAnswered(question, responses[question.number] ?? (question.type === 'multiple_choice' ? [] : {}));
        return (
          <button key={question.number} type="button" className={`exam-nav-item ${index === current ? 'is-current' : ''} ${isDone ? 'is-done' : ''}`} onClick={() => onGo(index)} aria-label={`Question ${index + 1}${isDone ? ', answered' : ''}`}>
            {index + 1}
          </button>
        );
      })}
    </nav>
  );
}
