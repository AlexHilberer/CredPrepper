export default function AnswerSelect({ options, value, answer, onChange, isRevealed, label }) {
  const isCorrect = value === answer;
  const state = !isRevealed || !value ? '' : isCorrect ? 'is-correct' : 'is-wrong';
  return (
    <span className={`answer-select ${state}`}>
      <select
        value={value || ''}
        onChange={event => onChange(event.target.value)}
        disabled={isRevealed}
        aria-label={label}
      >
        <option value="">Choose…</option>
        {options.map((option, index) => (
          <option key={index} value={option}>
            {option}
          </option>
        ))}
      </select>
      {isRevealed && !isCorrect && <span className="correct-answer">✓ {answer}</span>}
    </span>
  );
}
