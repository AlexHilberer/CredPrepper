import { useId, useEffect, useRef } from 'react';
import { clampShift, opensAbove } from '../lib/clampShift.js';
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
    popover.classList.remove('is-above');
    const { left, right, bottom, height } = popover.getBoundingClientRect();
    const shift = clampShift(left, right, document.documentElement.clientWidth);
    if (shift) popover.style.translate = `${shift}px`;
    const buttonTop = popover.previousElementSibling.getBoundingClientRect().top;
    if (opensAbove({ buttonTop, height, bottom, viewHeight: window.innerHeight })) popover.classList.add('is-above');
    else if (bottom > window.innerHeight) popover.scrollIntoView({ block: 'nearest' });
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
