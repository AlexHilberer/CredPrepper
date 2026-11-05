import { useCallback, useEffect, useRef, useState } from 'react';
import { failedState, loadingState, succeededState } from './fetchState.js';
import { createLatest } from './latest.js';

/**
 * Runs `load` whenever `dependencies` change or `reload()` is called; the answer of an older
 * request never replaces a newer one.
 */
export default function useFetch(load, dependencies) {
  const [state, setState] = useState({ data: null, error: null, isLoading: true });
  const [reloads, setReloads] = useState(0);
  const latest = useRef(createLatest());
  const reload = useCallback(() => setReloads(count => count + 1), []);

  useEffect(() => {
    const isCurrent = latest.current.begin();
    setState(loadingState);
    load()
      .then(data => isCurrent() && setState(succeededState(data)))
      .catch(error => isCurrent() && setState(previous => failedState(previous, error)));
    return () => latest.current.cancel();
  }, [...dependencies, reloads]);

  return { ...state, reload };
}
