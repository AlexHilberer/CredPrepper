import { useId, useEffect, useRef } from 'react';
import { clampShift } from '../lib/clampShift.js';
import usePopover from '../hooks/usePopover.js';

/**
 * A "?" button that explains its section: on hover (CSS), and on tap or Enter, closed with Escape
 * or a click elsewhere.
 */
export default function HelpTip({ label, children }) {
  const id = useId();
  const { isOpen, toggle, container } = usePopover();
  const text = useRef(null);

  useEffect(() => {
    const popover = text.current;
    if (!isOpen || !popover) return;
    popover.style.translate = '';
    const { left, right } = popover.getBoundingClientRect();
    const shift = clampShift(left, right, document.documentElement.clientWidth);
    if (shift) popover.style.translate = `${shift}px`;
  }, [isOpen]);
  return (
    <span className={`help-tip ${isOpen ? 'is-open' : ''}`} ref={container}>
      <button
        type="button"
        className="help-tip-button"
        aria-label={`Help: ${label}`}
        aria-expanded={isOpen}
        aria-describedby={id}
        onClick={toggle}
      >
        ?
      </button>
      <span role="tooltip" id={id} ref={text} className="help-tip-text">
        {children}
      </span>
    </span>
  );
}
