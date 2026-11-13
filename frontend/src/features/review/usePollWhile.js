import { useEffect, useRef } from 'react';

/** While `isOn`, calls `tick` every `intervalMs` (waiting for it to finish); a failed tick is tried again next round. */
export default function usePollWhile(isOn, tick, intervalMs) {
  const latest = useRef(tick);
  latest.current = tick;
  useEffect(() => {
    if (!isOn) return undefined;
    let isCancelled = false;
    let timer;
    const loop = async () => {
      try {
        await latest.current();
      } catch {
        // The next round asks again.
      }
      if (!isCancelled) timer = setTimeout(loop, intervalMs);
    };
    timer = setTimeout(loop, intervalMs);
    return () => {
      isCancelled = true;
      clearTimeout(timer);
    };
  }, [isOn, intervalMs]);
}
