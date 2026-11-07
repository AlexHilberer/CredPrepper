import { useId } from 'react';
import RichText from '../../../shared/ui/RichText.jsx';

export default function MultipleChoice({ question, response, onChange, isRevealed }) {
  const { choices, answers } = question.payload;
  const groupName = useId();
  const isMultiple = answers.length > 1;

  function toggle(label) {
    if (!isMultiple) return onChange([label]);
    onChange(response.includes(label) ? response.filter(value => value !== label) : [...response, label]);
  }

  return (
    <div className="choice-list" role={isMultiple ? 'group' : 'radiogroup'}>
      {isMultiple && <p className="hint">Select {answers.length} answers.</p>}
      {choices.map(choice => {
        const isSelected = response.includes(choice.label);
        const isAnswer = answers.includes(choice.label);
        const state = !isRevealed ? '' : isAnswer ? 'is-correct' : isSelected ? 'is-wrong' : 'is-dimmed';
        return (
          <label key={choice.label} className={`choice ${isSelected ? 'is-selected' : ''} ${state}`}>
            <input
              type={isMultiple ? 'checkbox' : 'radio'}
              name={groupName}
              checked={isSelected}
              disabled={isRevealed}
              onChange={() => toggle(choice.label)}
            />
            <span className="choice-label">{choice.label}</span>
            <RichText markdown={choice.text} className="choice-text" />
            {isRevealed && isAnswer && (
              <span className="result-icon" aria-label="Correct answer">
                ✓
              </span>
            )}
            {isRevealed && isSelected && !isAnswer && (
              <span className="result-icon" aria-label="Wrong answer">
                ✗
              </span>
            )}
          </label>
        );
      })}
    </div>
  );
}
