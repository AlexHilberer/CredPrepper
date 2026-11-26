import { cloneElement, useId, useRef } from 'react';
import { clampShift } from '../lib/clampShift.js';

const GAP = 10;

/**
 * A short explanation of a button that shows after a moment on hover and on keyboard focus (not on touch, where
 * the button just does its work). It is placed from the button's position on the screen, so no parent can clip
 * it: below the button, above when there is no room, and always inside the window. `children` is the one button
 * or link; it gets `aria-describedby`.
 */
export default function Tooltip({ text, children }) {
  const id = useId();
  const bubble = useRef(null);

  function place() {
    const element = bubble.current;
    if (!element) return;
    const owner = element.parentElement.getBoundingClientRect();
    const { width, height } = element.getBoundingClientRect();
    const centre = owner.left + owner.width / 2;
    const left =
      centre - width / 2 + clampShift(centre - width / 2, centre + width / 2, document.documentElement.clientWidth);
    const isAbove = owner.bottom + GAP + height > window.innerHeight - 8 && owner.top - GAP - height >= 8;
    element.style.left = `${left}px`;
    element.style.top = `${isAbove ? owner.top - GAP - height : owner.bottom + GAP}px`;
    element.style.setProperty('--arrow', `${centre - left}px`);
    element.classList.toggle('is-above', isAbove);
  }

  return (
    <span className="tip" onMouseEnter={place} onFocus={place}>
      {cloneElement(children, { 'aria-describedby': id })}
      <span role="tooltip" id={id} ref={bubble} className="tip-bubble">
        <span className="tip-hash" aria-hidden="true" />
        {text}
      </span>
    </span>
  );
}
