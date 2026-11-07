import { newSlot } from '../../domain/question/draftConvert.js';
import { insertAt, nextId, removeAt, removePlaceholder, replaceAt } from '../../shared/lib/listOps.js';
import Switch from '../../shared/ui/Switch.jsx';
import { AddButton, FieldError, RemoveButton } from '../../shared/ui/FormBits.jsx';
import { activeExampleIds } from './optionExamples.js';
import OptionExamples from './OptionExamples.jsx';
import { LayoutPicker, TemplateField } from './TemplateField.jsx';

function shiftAnswer(answerIndex, removedIndex) {
  if (answerIndex === removedIndex) return null;
  return answerIndex > removedIndex ? answerIndex - 1 : answerIndex;
}

export default function DragDropEditor({ draft, update, errors }) {
  const { dragDrop } = draft;
  const active = activeExampleIds('drag_drop', draft);
  const { items, slots, layout, template, reuse } = dragDrop;
  const setDragDrop = patch => update({ dragDrop: { ...dragDrop, ...patch } });
  const setSlot = (index, patch) => setDragDrop({ slots: replaceAt(slots, index, { ...slots[index], ...patch }) });

  function changeLayout(nextLayout) {
    const needsTemplate = nextLayout !== 'rows' && !template.trim();
    setDragDrop({
      layout: nextLayout,
      ...(needsTemplate ? { template: slots.map(slot => `{{${slot.id}}}`).join(' ') } : {}),
    });
  }

  function addSlot(position) {
    const id = nextId('target', slots);
    setDragDrop({
      slots: [...slots, newSlot(id)],
      ...(position === undefined ? {} : { template: insertAt(template, position, `{{${id}}}`) }),
    });
  }

  function removeItem(index) {
    setDragDrop({
      items: removeAt(items, index),
      slots: slots.map(slot => ({ ...slot, answerIndex: shiftAnswer(slot.answerIndex, index) })),
    });
  }

  return (
    <div className="editor-group" role="group" aria-label="Drag and drop">
      <p className="hint">Items are what the user drags; targets are where they drop them.</p>
      <LayoutPicker value={layout} onChange={changeLayout} />
      <OptionExamples
        type="drag_drop"
        ids={active.filter(id => ['rows', 'code', 'prose'].includes(id))}
        draft={draft}
        update={update}
      />
      <div className="editor-subsection">
        <span className="editor-label">
          Items <span className="required">*</span>
        </span>
        {items.map((item, index) => (
          <div key={index} className="editor-row">
            <input
              className="editor-input"
              id={`editor-item-${index}`}
              aria-invalid={Boolean(errors['payload.items'])}
              value={item}
              placeholder={`Item ${index + 1}`}
              aria-label={`Item ${index + 1}`}
              onChange={event => setDragDrop({ items: replaceAt(items, index, event.target.value) })}
            />
            <RemoveButton label="Remove item" onClick={() => removeItem(index)} isDisabled={items.length <= 2} />
          </div>
        ))}
        <AddButton onClick={() => setDragDrop({ items: [...items, ''] })}>Item</AddButton>
        <FieldError message={errors['payload.items']} />
      </div>
      <Switch checked={reuse} onChange={isReusable => setDragDrop({ reuse: isReusable })}>
        Items can be used more than once
      </Switch>
      <OptionExamples type="drag_drop" ids={active.filter(id => id === 'reuse')} draft={draft} update={update} />
      {layout !== 'rows' && (
        <TemplateField
          layout={layout}
          value={template}
          onChange={value => setDragDrop({ template: value })}
          onInsert={addSlot}
          insertLabel="target"
          error={errors['payload.template']}
        />
      )}
      {slots.map((slot, index) => {
        const path = `payload.slots.${index}`;
        return (
          <div key={slot.id} className="editor-card">
            <div className="editor-card-header">
              {layout === 'rows' ? (
                <input
                  className="editor-input"
                  id={`editor-slot-${index}-label`}
                  aria-invalid={Boolean(errors[`${path}.label`] ?? errors[`${path}.id`])}
                  value={slot.label}
                  placeholder="Target label"
                  aria-label={`Target ${index + 1} label`}
                  onChange={event => setSlot(index, { label: event.target.value })}
                />
              ) : (
                <code className="placeholder-id">{`{{${slot.id}}}`}</code>
              )}
              <RemoveButton
                label="Remove target"
                onClick={() =>
                  setDragDrop({ slots: removeAt(slots, index), template: removePlaceholder(template, slot.id) })
                }
                isDisabled={slots.length <= 1}
              />
            </div>
            <div className="editor-row">
              <span className="hint">Correct item</span>
              <select
                id={`editor-slot-${index}-answer`}
                aria-invalid={Boolean(errors[`${path}.answer`])}
                value={slot.answerIndex ?? ''}
                onChange={event =>
                  setSlot(index, { answerIndex: event.target.value === '' ? null : Number(event.target.value) })
                }
                aria-label={`Target ${index + 1} correct item`}
              >
                <option value="">Choose…</option>
                {items.map((item, itemIndex) => (
                  <option key={itemIndex} value={itemIndex}>
                    {item || `Item ${itemIndex + 1}`}
                  </option>
                ))}
              </select>
            </div>
            <FieldError message={errors[`${path}.label`] ?? errors[`${path}.answer`] ?? errors[`${path}.id`]} />
          </div>
        );
      })}
      {layout === 'rows' && <AddButton onClick={() => addSlot()}>Target</AddButton>}
      <p className="hint">Name the targets "Step 1", "Step 2" … to make an ordering question.</p>
      <FieldError message={errors['payload.slots']} />
      <OptionExamples type="drag_drop" ids={active.filter(id => id === 'ordering')} draft={draft} update={update} />
    </div>
  );
}
