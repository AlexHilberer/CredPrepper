import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Open state for a dropdown: closes on an outside click and on Escape (focus returns to the
 * trigger); `onKeyDown` sees the other keys while open.
 */
export default function usePopover({ onKeyDown } = {}) {
  const [isOpen, setIsOpen] = useState(false);
  const container = useRef(null);
  const keyHandler = useRef(onKeyDown);
  keyHandler.current = onKeyDown;
  const close = useCallback(() => setIsOpen(false), []);
  const toggle = useCallback(() => setIsOpen(open => !open), []);

  useEffect(() => {
    if (!isOpen) return undefined;
    const closeOnOutsideClick = event => !container.current?.contains(event.target) && setIsOpen(false);
    function handleKey(event) {
      if (event.key === 'Escape') {
        setIsOpen(false);
        container.current?.querySelector('[aria-expanded]')?.focus();
      } else {
        keyHandler.current?.(event, container.current);
      }
    }
    document.addEventListener('pointerdown', closeOnOutsideClick);
    document.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('pointerdown', closeOnOutsideClick);
      document.removeEventListener('keydown', handleKey);
    };
  }, [isOpen]);

  return { isOpen, toggle, close, container };
}
