import { useEffect, useId, useRef } from 'react';
import { createPortal } from 'react-dom';
import { FOCUSABLE, trapTarget } from '../lib/focusTrap.js';

const openDialogs = [];

function setPageInert(isInert) {
  const root = document.getElementById('root');
  if (!root) return;
  if (isInert) root.setAttribute('inert', '');
  else root.removeAttribute('inert');
}

/**
 * Modal shell; children render the `.dialog-body` and `.dialog-footer`. Focus moves in, stays in,
 * and returns on close.
 */
export default function Dialog({ title, onClose, isBusy = false, className = '', children }) {
  const titleId = useId();
  const dialog = useRef(null);
  const latest = useRef({ onClose, isBusy });
  latest.current = { onClose, isBusy };

  useEffect(() => {
    const token = {};
    const previouslyFocused = document.activeElement;
    openDialogs.push(token);
    setPageInert(true);
    if (!dialog.current.contains(document.activeElement)) {
      const items = [...dialog.current.querySelectorAll(FOCUSABLE)];
      (items.find(item => !item.closest('.dialog-header')) ?? items[0] ?? dialog.current).focus();
    }
    const closeOnEscape = event => {
      if (event.key === 'Escape' && openDialogs.at(-1) === token && !latest.current.isBusy) latest.current.onClose();
    };
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('keydown', closeOnEscape);
      openDialogs.splice(openDialogs.indexOf(token), 1);
      if (openDialogs.length === 0) setPageInert(false);
      if (document.body.contains(previouslyFocused)) previouslyFocused.focus();
    };
  }, []);

  function keepFocusInside(event) {
    if (event.key !== 'Tab') return;
    const items = [...dialog.current.querySelectorAll(FOCUSABLE)];
    const target = trapTarget(items.indexOf(document.activeElement), items.length, event.shiftKey);
    if (target === null) return;
    event.preventDefault();
    (items[target] ?? dialog.current).focus();
  }

  return createPortal(
    <div
      className={`dialog-backdrop ${className}`}
      onPointerDown={event => event.target === event.currentTarget && !isBusy && onClose()}
    >
      <section
        className="dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        ref={dialog}
        onKeyDown={keepFocusInside}
      >
        <header className="dialog-header">
          <h2 id={titleId} className="panel-title">
            {title}
          </h2>
          <button type="button" className="row-remove" onClick={onClose} disabled={isBusy} aria-label="Close">
            ×
          </button>
        </header>
        {children}
      </section>
    </div>,
    document.body,
  );
}
