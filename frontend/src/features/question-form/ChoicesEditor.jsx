import { LETTERS } from '../../domain/question/draftConvert.js';
import { removeAt, replaceAt } from '../../shared/lib/listOps.js';
import { AddButton, FieldError } from '../../shared/ui/FormBits.jsx';
import EditorRow from './EditorRow.jsx';
import { activeExampleIds } from './optionExamples.js';
import OptionExamples from './OptionExamples.jsx';

export default function ChoicesEditor({ draft, update, errors }) {
  const { choices } = draft;
  const setChoice = (index, patch) => update({ choices: replaceAt(choices, index, { ...choices[index], ...patch }) });
  return (
    <div className="editor-group" role="group" aria-label="Choices">
      <p className="hint">Tick every correct choice. Ticking more than one makes it a "choose N" question.</p>
      <OptionExamples
        type="multiple_choice"
        ids={activeExampleIds('multiple_choice', draft)}
        draft={draft}
        update={update}
      />
      {choices.map((choice, index) => (
        <EditorRow
          key={index}
          lead={
            <label className="correct-toggle" title="Correct answer">
              <input
                type="checkbox"
                id={`editor-choice-${index}-correct`}
                checked={choice.isCorrect}
                onChange={event => setChoice(index, { isCorrect: event.target.checked })}
                aria-label={`Choice ${LETTERS[index]} is correct`}
              />
              <span>{LETTERS[index]}</span>
            </label>
          }
          id={`editor-choice-${index}`}
          isInvalid={Boolean(errors[`payload.choices.${index}.text`])}
          value={choice.text}
          placeholder={`Choice ${LETTERS[index]}`}
          label={`Choice ${LETTERS[index]}`}
          onChange={text => setChoice(index, { text })}
          removeLabel={`Remove choice ${LETTERS[index]}`}
          onRemove={() => update({ choices: removeAt(choices, index) })}
          isRemoveDisabled={choices.length <= 2}
          error={errors[`payload.choices.${index}.text`]}
        />
      ))}
      <AddButton
        onClick={() => update({ choices: [...choices, { text: '', isCorrect: false }] })}
        isDisabled={choices.length >= LETTERS.length}
      >
        Choice
      </AddButton>
      <FieldError message={errors['payload.choices'] ?? errors['payload.answers']} />
    </div>
  );
}
