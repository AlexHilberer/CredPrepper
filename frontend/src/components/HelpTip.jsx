import { useId } from 'react';
import usePopover from '../hooks/usePopover.js';

/**
 * A "?" button that explains its section: on hover (CSS), and on tap or Enter, closed with Escape
 * or a click elsewhere.
 */
export default function HelpTip({ label, children }) {
  const id = useId();
  const { isOpen, toggle, container } = usePopover();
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
      <span role="tooltip" id={id} className="help-tip-text">
        {children}
      </span>
    </span>
  );
}
