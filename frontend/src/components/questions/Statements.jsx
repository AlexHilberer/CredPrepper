import RichText from '../RichText.jsx';

export default function Statements({ question, response, onChange, isRevealed }) {
  const { statements, columns } = question.payload;
  return (
    <table className="statements">
      <thead>
        <tr>
          <th>Statement</th>
          {columns.map(column => <th key={column}>{column}</th>)}
        </tr>
      </thead>
      <tbody>
        {statements.map((statement, index) => (
          <tr key={index}>
            <td><RichText markdown={statement.text} /></td>
            {columns.map(column => {
              const isSelected = response[index] === column;
              const isAnswer = statement.answer === column;
              const state = !isRevealed ? '' : isAnswer ? 'is-correct' : isSelected ? 'is-wrong' : '';
              return (
                <td key={column} className={`statement-cell ${state}`}>
                  <input
                    type="radio"
                    name={`question-${question.number}-statement-${index}`}
                    checked={isSelected}
                    disabled={isRevealed}
                    onChange={() => onChange({ ...response, [index]: column })}
                    aria-label={`${statement.text}: ${column}`}
                  />
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
