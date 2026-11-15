import { newSlot } from '../../domain/question/draftConvert.js';
import { removeAt, replaceAt, shiftAnswer } from '../../shared/lib/listOps.js';
import Switch from '../../shared/ui/Switch.jsx';
import { AddButton, FieldError } from '../../shared/ui/FormBits.jsx';
import EditorRow from './EditorRow.jsx';
import { activeExampleIds } from './optionExamples.js';
import OptionExamples from './OptionExamples.jsx';
import PlaceholderCardHeader from './PlaceholderCardHeader.jsx';
import { LayoutPicker, TemplateField } from './TemplateField.jsx';
import useTemplatedList from './useTemplatedList.js';

export default function DragDropEditor({ draft, update, errors }) {
  const active = activeExampleIds('drag_drop', draft);
  const {
    list: slots,
    layout,
    set: setDragDrop,
    setItem: setSlot,
    changeLayout,
    add: addSlot,
    removeAt: removeSlot,
    templateProps,
  } = useTemplatedList({ draft, update, draftKey: 'dragDrop', listKey: 'slots', prefix: 'target', factory: newSlot });
  const { items, reuse } = draft.dragDrop;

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
          <EditorRow
            key={index}
            id={`editor-item-${index}`}
            isInvalid={Boolean(errors['payload.items'])}
            value={item}
            placeholder={`Item ${index + 1}`}
            label={`Item ${index + 1}`}
            onChange={text => setDragDrop({ items: replaceAt(items, index, text) })}
            removeLabel="Remove item"
            onRemove={() => removeItem(index)}
            isRemoveDisabled={items.length <= 2}
          />
        ))}
        <AddButton onClick={() => setDragDrop({ items: [...items, ''] })}>Item</AddButton>
        <FieldError message={errors['payload.items']} />
      </div>
      <Switch checked={reuse} onChange={isReusable => setDragDrop({ reuse: isReusable })}>
        Items can be used more than once
      </Switch>
      <OptionExamples type="drag_drop" ids={active.filter(id => id === 'reuse')} draft={draft} update={update} />
      {layout !== 'rows' && (
        <TemplateField {...templateProps} insertLabel="target" error={errors['payload.template']} />
      )}
      {slots.map((slot, index) => {
        const path = `payload.slots.${index}`;
        return (
          <div key={slot.id} className="editor-card">
            <PlaceholderCardHeader
              layout={layout}
              item={slot}
              index={index}
              noun="Target"
              idPrefix="slot"
              labelPlaceholder="Target label"
              isInvalid={Boolean(errors[`${path}.label`] ?? errors[`${path}.id`])}
              onLabel={label => setSlot(index, { label })}
              onRemove={() => removeSlot(index)}
              isRemoveDisabled={slots.length <= 1}
            />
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
