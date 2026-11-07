import AreaPicker from './AreaPicker.jsx';

const HINTS = {
  no_area: 'This question belongs to no area yet.',
  reveal_only:
    'The answer is shown only as a reveal, usually an image. Consider writing it as text, or accept it as it is.',
};

/** The problems of one question, each with what a reviewer can do about it. */
export default function ProblemList({ question, areas, onSetArea, onAccept, isBusy = false }) {
  return (
    <ul className="problem-list">
      {question.problems.map(problem => (
        <li key={problem.id}>
          <span className={`chip ${problem.accepted ? '' : 'chip-danger'}`}>
            {problem.label}
            {problem.accepted ? ' · accepted' : ''}
          </span>
          {!problem.accepted && <span className="hint">{HINTS[problem.id]}</span>}
          <span className="problem-actions">
            {problem.id === 'no_area' && !problem.accepted && (
              <AreaPicker question={question} areas={areas} onSet={onSetArea} isBusy={isBusy} />
            )}
            <button
              type="button"
              className="button button-text"
              disabled={isBusy}
              onClick={() => onAccept(question, problem.id, !problem.accepted)}
            >
              {problem.accepted ? 'Reopen' : 'Accept'}
            </button>
          </span>
        </li>
      ))}
    </ul>
  );
}
