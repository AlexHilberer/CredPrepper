import { useEffect, useRef } from 'react';
import { clipboardImage, shouldCatchPaste } from '../pasteTarget.js';

/** Calls `onImage(file)` for a picture pasted onto the page while no text field has the focus. */
export default function usePasteImage(onImage, isEnabled = true) {
  const latest = useRef(onImage);
  latest.current = onImage;
  useEffect(() => {
    if (!isEnabled) return undefined;
    function handlePaste(event) {
      if (!shouldCatchPaste(event)) return;
      event.preventDefault();
      latest.current(clipboardImage(event.clipboardData));
    }
    document.addEventListener('paste', handlePaste);
    return () => document.removeEventListener('paste', handlePaste);
  }, [isEnabled]);
}
