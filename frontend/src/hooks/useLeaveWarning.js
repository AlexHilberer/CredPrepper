import { useEffect } from 'react';

/** While `isActive`, closing or reloading the tab asks for confirmation (work in the page would be lost). */
export default function useLeaveWarning(isActive) {
  useEffect(() => {
    if (!isActive) return undefined;
    const warn = event => {
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [isActive]);
}
