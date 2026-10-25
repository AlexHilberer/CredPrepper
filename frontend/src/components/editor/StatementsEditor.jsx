import { removeAt, replaceAt } from '../../listOps.js';
import Segmented from '../Segmented.jsx';
import { AddButton, FieldError, RemoveButton } from './FormBits.jsx';

export default function StatementsEditor({ draft, update, errors }) {
  const { statements, statementColumns } = draft;
  const setStatement = (index, patch) => update({ statements: replaceAt(statements, index, { ...statements[index], ...patch }) });
  return (
    <fieldset className="editor-section">
      <legend>Statements</legend>
      <p className="hint">Each statement is answered with {statementColumns.join(' or ')}.</p>
      {statements.map((statement, index) => (
        <div key={index}>
          <div className="editor-row">
            <input className="editor-input" value={statement.text} placeholder={`Statement ${index + 1}`} aria-label={`Statement ${index + 1}`} onChange={event => setStatement(index, { text: event.target.value })} />
            <Segmented label={`Statement ${index + 1} answer`} options={statementColumns.map(column => [column, column])} value={statement.answer} onChange={answer => setStatement(index, { answer })} />
            <RemoveButton label="Remove statement" onClick={() => update({ statements: removeAt(statements, index) })} isDisabled={statements.length <= 1} />
          </div>
          <FieldError message={errors[`payload.statements.${index}.text`] ?? errors[`payload.statements.${index}.answer`]} />
        </div>
      ))}
      <AddButton onClick={() => update({ statements: [...statements, { text: '', answer: statementColumns[0] }] })}>Statement</AddButton>
    </fieldset>
  );
}
