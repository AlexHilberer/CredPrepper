import { useRef, useState } from 'react';
import RichText from '../../../shared/ui/RichText.jsx';
import Template from './Template.jsx';
import { isOrdering, moveItem, tapAction } from '../dragDrop.js';

const POOL = 'pool';

export default function DragDrop({ question, response, onChange, isRevealed }) {
  const { items, slots, template, templateMode, reuse } = question.payload;
  const dragged = useRef(null);
  const [hoveredTarget, setHoveredTarget] = useState(null);
  const [selection, setSelection] = useState(null);
  const usedItems = new Set(Object.values(response));
  const slotsById = Object.fromEntries(slots.map(slot => [slot.id, slot]));
  const ordered = isOrdering(question.payload);
  const rowSlots = [...slots].sort((a, b) => a.index - b.index).filter(slot => !template?.includes(`{{${slot.id}}}`));

  function tap(event) {
    if (isRevealed) return;
    const next = tapAction(response, selection, event, reuse);
    setSelection(next.selection);
    if (next.response !== response) onChange(next.response);
  }

  const pressKeys = action => event => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      action();
    } else if (event.key === 'Escape') {
      setSelection(null);
    }
  };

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
          className={[
            'drop-slot',
            item && 'is-filled',
            hoveredTarget === slot.id && 'is-hovered',
            selection?.fromSlotId === slot.id && 'is-picked',
            result,
          ]
            .filter(Boolean)
            .join(' ')}
          aria-label={`${slot.label || `Target ${slot.index + 1}`}: ${item || 'empty'}`}
          {...(isRevealed
            ? {}
            : {
                role: 'button',
                tabIndex: 0,
                'aria-pressed': selection?.fromSlotId === slot.id,
                onClick: () => tap({ kind: 'slot', slotId: slot.id }),
                onKeyDown: pressKeys(() => tap({ kind: 'slot', slotId: slot.id })),
              })}
          {...dropProps(slot.id)}
        >
          {item ? (
            <span className="drag-item" {...dragProps(item, slot.id)}>
              {item}
            </span>
          ) : (
            <span className="drop-placeholder">Drop here</span>
          )}
        </span>
        {isRevealed && item !== slot.answer && <span className="correct-answer">✓ {slot.answer}</span>}
      </span>
    );
  };

  return (
    <div className={selection ? 'has-selection' : ''}>
      <div
        className={`drag-pool ${hoveredTarget === POOL ? 'is-hovered' : ''}`}
        {...dropProps(null)}
        onClick={isRevealed ? undefined : () => tap({ kind: 'pool' })}
      >
        {items.map((item, index) => {
          const isUsed = !reuse && usedItems.has(item);
          const isSelected = selection?.item === item && !selection.fromSlotId;
          const pick = () => tap({ kind: 'item', item });
          return (
            <span
              key={index}
              className={`drag-item ${isUsed ? 'is-used' : ''} ${isSelected ? 'is-selected' : ''}`}
              {...(isUsed ? {} : dragProps(item, null))}
              {...(isUsed || isRevealed
                ? {}
                : {
                    role: 'button',
                    tabIndex: 0,
                    'aria-pressed': isSelected,
                    onClick: event => {
                      event.stopPropagation();
                      pick();
                    },
                    onKeyDown: pressKeys(pick),
                  })}
            >
              {item}
            </span>
          );
        })}
      </div>
      {!isRevealed && (
        <p className="hint" aria-live="polite">
          {selection
            ? `Selected “${selection.item}”. Tap a target to put it there${selection.fromSlotId ? ', or the item list to take it out' : ''}.`
            : ordered
              ? 'Put the actions in order: drag them onto the numbered steps, or tap an action and then a step. ' +
                'Tap a placed action to pick it up again.'
              : 'Drag items onto the targets, or tap an item and then a target. Tap a placed item to pick it up again.' +
                (reuse ? ' Items can be used more than once.' : '')}
        </p>
      )}
      {template && (
        <Template
          template={template}
          mode={templateMode}
          renderBlank={id => (slotsById[id] ? renderSlot(slotsById[id]) : `{{${id}}}`)}
        />
      )}
      {ordered && (
        <ol className="ordering-steps" aria-label="Steps in order">
          {rowSlots.map((slot, position) => (
            <li className="ordering-step" key={slot.id}>
              <span className="ordering-number" aria-hidden="true">
                {position + 1}
              </span>
              {renderSlot(slot)}
            </li>
          ))}
        </ol>
      )}
      {!ordered && rowSlots.length > 0 && (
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
