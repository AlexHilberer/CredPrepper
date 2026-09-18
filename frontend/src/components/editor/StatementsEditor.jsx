import { removeAt, replaceAt } from '../../questionDraft.js';
import { AddButton, FieldError, RemoveButton } from './FormBits.jsx';

export default function StatementsEditor({ draft, update, errors }) {
  const { statements, statementColumns } = draft;
  const setStatement = (index, patch) => update({ statements: replaceAt(statements, index, { ...statements[index], ...patch }) });
  return (
    <fieldset className="editor-section">
      <legend>statements</legend>
      <p className="hint">Each statement is answered with {statementColumns.join(' or ')}.</p>
      {statements.map((statement, index) => (
        <div key={index}>
          <div className="editor-row">
            <input className="editor-input" value={statement.text} placeholder={`Statement ${index + 1}`} aria-label={`Statement ${index + 1}`} onChange={event => setStatement(index, { text: event.target.value })} />
            <div className="segmented" role="radiogroup" aria-label={`Statement ${index + 1} answer`}>
              {statementColumns.map(column => (
                <label key={column} className={statement.answer === column ? 'is-active' : ''}>
                  <input type="radio" name={`statement-${index}`} checked={statement.answer === column} onChange={() => setStatement(index, { answer: column })} />
                  {column}
                </label>
              ))}
            </div>
            <RemoveButton label="Remove statement" onClick={() => update({ statements: removeAt(statements, index) })} isDisabled={statements.length <= 1} />
          </div>
          <FieldError message={errors[`payload.statements.${index}.text`] ?? errors[`payload.statements.${index}.answer`]} />
        </div>
      ))}
      <AddButton onClick={() => update({ statements: [...statements, { text: '', answer: statementColumns[0] }] })}>statement</AddButton>
    </fieldset>
  );
}
