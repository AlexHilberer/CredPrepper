import { newBlank } from '../../domain/question/draftConvert.js';
import { removeAt, replaceAt, shiftAnswer } from '../../shared/lib/listOps.js';
import { AddButton, FieldError } from '../../shared/ui/FormBits.jsx';
import EditorRow from './EditorRow.jsx';
import { activeExampleIds } from './optionExamples.js';
import OptionExamples from './OptionExamples.jsx';
import PlaceholderCardHeader from './PlaceholderCardHeader.jsx';
import { LayoutPicker, TemplateField } from './TemplateField.jsx';
import useTemplatedList from './useTemplatedList.js';

export default function DropdownEditor({ draft, update, errors }) {
  const {
    list: blanks,
    layout,
    changeLayout,
    add,
    removeAt: removeBlank,
    setItem: setBlank,
    templateProps,
  } = useTemplatedList({ draft, update, draftKey: 'dropdown', listKey: 'blanks', prefix: 'blank', factory: newBlank });

  return (
    <div className="editor-group" role="group" aria-label="Dropdowns">
      <LayoutPicker value={layout} onChange={changeLayout} />
      <OptionExamples type="dropdown" ids={activeExampleIds('dropdown', draft)} draft={draft} update={update} />
      {layout !== 'rows' && (
        <TemplateField {...templateProps} insertLabel="dropdown" error={errors['payload.template']} />
      )}
      {blanks.map((blank, index) => {
        const path = `payload.blanks.${index}`;
        return (
          <div key={blank.id} className="editor-card">
            <PlaceholderCardHeader
              layout={layout}
              item={blank}
              index={index}
              noun="Dropdown"
              idPrefix="blank"
              labelPlaceholder="What is this dropdown for?"
              isInvalid={Boolean(errors[`${path}.label`] ?? errors[`${path}.id`])}
              onLabel={label => setBlank(index, { label })}
              onRemove={() => removeBlank(index)}
              isRemoveDisabled={blanks.length <= 1}
            />
            <FieldError message={errors[`${path}.label`]} />
            <p className="hint">Options, with the correct one marked.</p>
            {blank.options.map((option, optionIndex) => (
              <EditorRow
                key={optionIndex}
                lead={
                  <label className="correct-toggle" title="Correct answer">
                    <input
                      type="radio"
                      id={`editor-blank-${index}-answer-${optionIndex}`}
                      name={`${blank.id}-answer`}
                      checked={blank.answerIndex === optionIndex}
                      onChange={() => setBlank(index, { answerIndex: optionIndex })}
                      aria-label={`Option ${optionIndex + 1} is correct`}
                    />
                  </label>
                }
                id={`editor-blank-${index}-option-${optionIndex}`}
                isInvalid={Boolean(errors[`${path}.options`])}
                value={option}
                placeholder={`Option ${optionIndex + 1}`}
                label={`Dropdown ${index + 1} option ${optionIndex + 1}`}
                onChange={text => setBlank(index, { options: replaceAt(blank.options, optionIndex, text) })}
                removeLabel="Remove option"
                onRemove={() =>
                  setBlank(index, {
                    options: removeAt(blank.options, optionIndex),
                    answerIndex: shiftAnswer(blank.answerIndex, optionIndex),
                  })
                }
                isRemoveDisabled={blank.options.length <= 2}
              />
            ))}
            <AddButton onClick={() => setBlank(index, { options: [...blank.options, ''] })}>Option</AddButton>
            <FieldError message={errors[`${path}.options`] ?? errors[`${path}.answer`] ?? errors[`${path}.id`]} />
          </div>
        );
      })}
      {layout === 'rows' && <AddButton onClick={() => add()}>Dropdown</AddButton>}
    </div>
  );
}
