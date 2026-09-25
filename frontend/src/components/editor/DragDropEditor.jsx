import { insertAt, newSlot, nextId, removeAt, removePlaceholder, replaceAt } from '../../questionDraft.js';
import { AddButton, FieldError, RemoveButton } from './FormBits.jsx';
import { LayoutPicker, TemplateField } from './TemplateField.jsx';

function shiftAnswer(answerIndex, removedIndex) {
  if (answerIndex === removedIndex) return null;
  return answerIndex > removedIndex ? answerIndex - 1 : answerIndex;
}

export default function DragDropEditor({ draft, update, errors }) {
  const { dragDrop } = draft;
  const { items, slots, layout, template, reuse } = dragDrop;
  const setDragDrop = patch => update({ dragDrop: { ...dragDrop, ...patch } });
  const setSlot = (index, patch) => setDragDrop({ slots: replaceAt(slots, index, { ...slots[index], ...patch }) });

  function changeLayout(nextLayout) {
    const needsTemplate = nextLayout !== 'rows' && !template.trim();
    setDragDrop({ layout: nextLayout, ...(needsTemplate ? { template: slots.map(slot => `{{${slot.id}}}`).join(' ') } : {}) });
  }

  function addSlot(position) {
    const id = nextId('target', slots);
    setDragDrop({ slots: [...slots, newSlot(id)], ...(position === undefined ? {} : { template: insertAt(template, position, `{{${id}}}`) }) });
  }

  function removeItem(index) {
    setDragDrop({ items: removeAt(items, index), slots: slots.map(slot => ({ ...slot, answerIndex: shiftAnswer(slot.answerIndex, index) })) });
  }

  return (
    <fieldset className="editor-section">
      <legend>Drag &amp; drop</legend>
      <p className="hint">Items are what the user drags; targets are where they drop them.</p>
      <div className="editor-subsection">
        <span className="editor-label">Items <span className="required">*</span></span>
        {items.map((item, index) => (
          <div key={index} className="editor-row">
            <input className="editor-input" value={item} placeholder={`Item ${index + 1}`} aria-label={`Item ${index + 1}`} onChange={event => setDragDrop({ items: replaceAt(items, index, event.target.value) })} />
            <RemoveButton label="Remove item" onClick={() => removeItem(index)} isDisabled={items.length <= 2} />
          </div>
        ))}
        <AddButton onClick={() => setDragDrop({ items: [...items, ''] })}>Item</AddButton>
        <FieldError message={errors['payload.items']} />
      </div>
      <label className="switch">
        <input type="checkbox" checked={reuse} onChange={event => setDragDrop({ reuse: event.target.checked })} />
        <span className="switch-track" aria-hidden="true" />
        Items can be used more than once
      </label>
      <LayoutPicker value={layout} onChange={changeLayout} />
      {layout !== 'rows' && (
        <TemplateField layout={layout} value={template} onChange={value => setDragDrop({ template: value })} onInsert={addSlot} insertLabel="target" error={errors['payload.template']} />
      )}
      {slots.map((slot, index) => {
        const path = `payload.slots.${index}`;
        return (
          <div key={slot.id} className="editor-card">
            <div className="editor-card-header">
              {layout === 'rows'
                ? <input className="editor-input" value={slot.label} placeholder="Target label" aria-label={`Target ${index + 1} label`} onChange={event => setSlot(index, { label: event.target.value })} />
                : <code className="placeholder-id">{`{{${slot.id}}}`}</code>}
              <RemoveButton label="Remove target" onClick={() => setDragDrop({ slots: removeAt(slots, index), template: removePlaceholder(template, slot.id) })} isDisabled={slots.length <= 1} />
            </div>
            <div className="editor-row">
              <span className="hint">Correct item</span>
              <select value={slot.answerIndex ?? ''} onChange={event => setSlot(index, { answerIndex: event.target.value === '' ? null : Number(event.target.value) })} aria-label={`Target ${index + 1} correct item`}>
                <option value="">Choose…</option>
                {items.map((item, itemIndex) => <option key={itemIndex} value={itemIndex}>{item || `Item ${itemIndex + 1}`}</option>)}
              </select>
            </div>
            <FieldError message={errors[`${path}.label`] ?? errors[`${path}.answer`] ?? errors[`${path}.id`]} />
          </div>
        );
      })}
      {layout === 'rows' && <AddButton onClick={() => addSlot()}>Target</AddButton>}
      <FieldError message={errors['payload.slots']} />
    </fieldset>
  );
}
