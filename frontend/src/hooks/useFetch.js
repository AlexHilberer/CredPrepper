import { useCallback, useEffect, useRef, useState } from 'react';
import { createLatest } from './latest.js';

/** Runs `load` whenever `dependencies` change or `reload()` is called; the answer of an older request never replaces a newer one. */
export default function useFetch(load, dependencies) {
  const [state, setState] = useState({ data: null, error: null, isLoading: true });
  const [reloads, setReloads] = useState(0);
  const latest = useRef(createLatest());
  const reload = useCallback(() => setReloads(count => count + 1), []);

  useEffect(() => {
    const isCurrent = latest.current.begin();
    setState(previous => ({ ...previous, error: null, isLoading: true }));
    load()
      .then(data => isCurrent() && setState({ data, error: null, isLoading: false }))
      .catch(error => isCurrent() && setState({ data: null, error, isLoading: false }));
    return () => latest.current.cancel();
  }, [...dependencies, reloads]);

  return { ...state, reload };
}
