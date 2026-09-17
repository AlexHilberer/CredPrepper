import { useRef, useState } from 'react';
import RichText from '../RichText.jsx';
import Template from './Template.jsx';
import { moveItem } from '../../dragDrop.js';

const POOL = 'pool';

export default function DragDrop({ question, response, onChange, isRevealed }) {
  const { items, slots, template, templateMode, reuse } = question.payload;
  const dragged = useRef(null);
  const [hoveredTarget, setHoveredTarget] = useState(null);
  const usedItems = new Set(Object.values(response));
  const slotsById = Object.fromEntries(slots.map(slot => [slot.id, slot]));
  const rowSlots = [...slots].sort((a, b) => a.index - b.index).filter(slot => !template?.includes(`{{${slot.id}}}`));

  function dragProps(item, fromSlotId) {
    return {
      draggable: !isRevealed,
      onDragStart: event => {
        dragged.current = { item, fromSlotId };
        event.dataTransfer.effectAllowed = 'move';
        event.dataTransfer.setData('text/plain', item);
      },
      onDragEnd: () => {
        dragged.current = null;
        setHoveredTarget(null);
      },
    };
  }

  function dropProps(slotId) {
    const target = slotId ?? POOL;
    return {
      onDragOver: event => {
        if (!dragged.current || isRevealed) return;
        event.preventDefault();
        setHoveredTarget(target);
      },
      onDragLeave: () => setHoveredTarget(current => (current === target ? null : current)),
      onDrop: event => {
        event.preventDefault();
        setHoveredTarget(null);
        if (dragged.current && !isRevealed) onChange(moveItem(response, dragged.current, slotId, reuse));
      },
    };
  }

  const renderSlot = slot => {
    const item = response[slot.id];
    const result = !isRevealed || !item ? '' : item === slot.answer ? 'is-correct' : 'is-wrong';
    return (
      <span className="drop-slot-wrapper">
        <span
          className={`drop-slot ${item ? 'is-filled' : ''} ${hoveredTarget === slot.id ? 'is-hovered' : ''} ${result}`}
          aria-label={`${slot.label || `Target ${slot.index + 1}`}: ${item || 'empty'}`}
          {...dropProps(slot.id)}
        >
          {item
            ? <span className="drag-item" {...dragProps(item, slot.id)}>{item}</span>
            : <span className="drop-placeholder">Drop here</span>}
        </span>
        {isRevealed && item !== slot.answer && <span className="correct-answer">✓ {slot.answer}</span>}
      </span>
    );
  };

  return (
    <div className="drag-drop">
      <div className={`drag-pool ${hoveredTarget === POOL ? 'is-hovered' : ''}`} {...dropProps(null)}>
        {items.map((item, index) => {
          const isUsed = !reuse && usedItems.has(item);
          return (
            <span key={index} className={`drag-item ${isUsed ? 'is-used' : ''}`} {...(isUsed ? {} : dragProps(item, null))}>
              {item}
            </span>
          );
        })}
      </div>
      {!isRevealed && (
        <p className="hint">
          Drag items onto the targets. Drag a placed item back here to remove it.{reuse ? ' Items can be used more than once.' : ''}
        </p>
      )}
      {template && <Template template={template} mode={templateMode} renderBlank={id => (slotsById[id] ? renderSlot(slotsById[id]) : `{{${id}}}`)} />}
      {rowSlots.length > 0 && (
        <div className="answer-rows">
          {rowSlots.map(slot => (
            <div className="answer-row" key={slot.id}>
              <RichText markdown={slot.label || `Target ${slot.index + 1}`} className="answer-row-label" />
              {renderSlot(slot)}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
