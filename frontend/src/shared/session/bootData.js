import { useEffect, useState } from 'react';
import { api } from '../lib/api.js';

let loading = null;

/** Starts (once) the two reads the start page shows, so they run while the person is still being signed in; never rejects. */
export const prefetchStartData = () => (loading ??= Promise.allSettled([api.providers(), api.allExams()]));

/** True once the start page's data has arrived or failed; true at once when `isWanted` is false (other pages). */
export function useStartDataReady(isWanted) {
  const [isDone, setIsDone] = useState(false);
  useEffect(() => {
    if (!isWanted) return undefined;
    let isCurrent = true;
    prefetchStartData().then(() => isCurrent && setIsDone(true));
    return () => {
      isCurrent = false;
    };
  }, [isWanted]);
  return !isWanted || isDone;
}
