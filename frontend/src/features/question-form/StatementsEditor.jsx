import { removeAt, replaceAt } from '../../shared/lib/listOps.js';
import Segmented from '../../shared/ui/Segmented.jsx';
import { AddButton } from '../../shared/ui/FormBits.jsx';
import EditorRow from './EditorRow.jsx';
import OptionExamples from './OptionExamples.jsx';

export default function StatementsEditor({ draft, update, errors }) {
  const { statements, statementColumns } = draft;
  const setStatement = (index, patch) =>
    update({ statements: replaceAt(statements, index, { ...statements[index], ...patch }) });
  return (
    <div className="editor-group" role="group" aria-label="Statements">
      <p className="hint">Each statement is answered with {statementColumns.join(' or ')}.</p>
      <OptionExamples type="statements" ids={['yes_no']} draft={draft} update={update} />
      {statements.map((statement, index) => (
        <EditorRow
          key={index}
          id={`editor-statement-${index}`}
          isInvalid={Boolean(errors[`payload.statements.${index}.text`])}
          value={statement.text}
          placeholder={`Statement ${index + 1}`}
          label={`Statement ${index + 1}`}
          onChange={text => setStatement(index, { text })}
          middle={
            <Segmented
              label={`Statement ${index + 1} answer`}
              options={statementColumns.map(column => [column, column])}
              value={statement.answer}
              onChange={answer => setStatement(index, { answer })}
            />
          }
          removeLabel="Remove statement"
          onRemove={() => update({ statements: removeAt(statements, index) })}
          isRemoveDisabled={statements.length <= 1}
          error={errors[`payload.statements.${index}.text`] ?? errors[`payload.statements.${index}.answer`]}
        />
      ))}
      <AddButton onClick={() => update({ statements: [...statements, { text: '', answer: statementColumns[0] }] })}>
        Statement
      </AddButton>
    </div>
  );
}
