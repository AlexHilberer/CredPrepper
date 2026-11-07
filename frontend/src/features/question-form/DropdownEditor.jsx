import { newBlank } from '../../domain/question/draftConvert.js';
import { insertAt, nextId, removeAt, removePlaceholder, replaceAt } from '../../shared/lib/listOps.js';
import { AddButton, FieldError, RemoveButton } from '../../shared/ui/FormBits.jsx';
import { activeExampleIds } from './optionExamples.js';
import OptionExamples from './OptionExamples.jsx';
import { LayoutPicker, TemplateField } from './TemplateField.jsx';

function shiftAnswer(answerIndex, removedIndex) {
  if (answerIndex === removedIndex) return null;
  return answerIndex > removedIndex ? answerIndex - 1 : answerIndex;
}

export default function DropdownEditor({ draft, update, errors }) {
  const { dropdown } = draft;
  const { blanks, layout, template } = dropdown;
  const setDropdown = patch => update({ dropdown: { ...dropdown, ...patch } });
  const setBlank = (index, patch) => setDropdown({ blanks: replaceAt(blanks, index, { ...blanks[index], ...patch }) });

  function changeLayout(nextLayout) {
    const needsTemplate = nextLayout !== 'rows' && !template.trim();
    setDropdown({
      layout: nextLayout,
      ...(needsTemplate ? { template: blanks.map(blank => `{{${blank.id}}}`).join(' ') } : {}),
    });
  }

  function addBlank(position) {
    const id = nextId('blank', blanks);
    setDropdown({
      blanks: [...blanks, newBlank(id)],
      ...(position === undefined ? {} : { template: insertAt(template, position, `{{${id}}}`) }),
    });
  }

  return (
    <div className="editor-group" role="group" aria-label="Dropdowns">
      <LayoutPicker value={layout} onChange={changeLayout} />
      <OptionExamples type="dropdown" ids={activeExampleIds('dropdown', draft)} draft={draft} update={update} />
      {layout !== 'rows' && (
        <TemplateField
          layout={layout}
          value={template}
          onChange={value => setDropdown({ template: value })}
          onInsert={addBlank}
          insertLabel="dropdown"
          error={errors['payload.template']}
        />
      )}
      {blanks.map((blank, index) => {
        const path = `payload.blanks.${index}`;
        return (
          <div key={blank.id} className="editor-card">
            <div className="editor-card-header">
              {layout === 'rows' ? (
                <input
                  className="editor-input"
                  id={`editor-blank-${index}-label`}
                  aria-invalid={Boolean(errors[`${path}.label`] ?? errors[`${path}.id`])}
                  value={blank.label}
                  placeholder="What is this dropdown for?"
                  aria-label={`Dropdown ${index + 1} label`}
                  onChange={event => setBlank(index, { label: event.target.value })}
                />
              ) : (
                <code className="placeholder-id">{`{{${blank.id}}}`}</code>
              )}
              <RemoveButton
                label="Remove dropdown"
                onClick={() =>
                  setDropdown({ blanks: removeAt(blanks, index), template: removePlaceholder(template, blank.id) })
                }
                isDisabled={blanks.length <= 1}
              />
            </div>
            <FieldError message={errors[`${path}.label`]} />
            <p className="hint">Options, with the correct one marked.</p>
            {blank.options.map((option, optionIndex) => (
              <div key={optionIndex} className="editor-row">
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
                <input
                  className="editor-input"
                  id={`editor-blank-${index}-option-${optionIndex}`}
                  aria-invalid={Boolean(errors[`${path}.options`])}
                  value={option}
                  placeholder={`Option ${optionIndex + 1}`}
                  aria-label={`Dropdown ${index + 1} option ${optionIndex + 1}`}
                  onChange={event =>
                    setBlank(index, { options: replaceAt(blank.options, optionIndex, event.target.value) })
                  }
                />
                <RemoveButton
                  label="Remove option"
                  onClick={() =>
                    setBlank(index, {
                      options: removeAt(blank.options, optionIndex),
                      answerIndex: shiftAnswer(blank.answerIndex, optionIndex),
                    })
                  }
                  isDisabled={blank.options.length <= 2}
                />
              </div>
            ))}
            <AddButton onClick={() => setBlank(index, { options: [...blank.options, ''] })}>Option</AddButton>
            <FieldError message={errors[`${path}.options`] ?? errors[`${path}.answer`] ?? errors[`${path}.id`]} />
          </div>
        );
      })}
      {layout === 'rows' && <AddButton onClick={() => addBlank()}>Dropdown</AddButton>}
    </div>
  );
}
