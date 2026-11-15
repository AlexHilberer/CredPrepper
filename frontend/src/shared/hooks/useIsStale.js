import { useState } from 'react';
import { isStale, trackLoaded } from './staleKey.js';

/**
 * True while `data` (from a useFetch) still answers an older `key` than the current one, so a list can
 * hide its old rows and show a spinner; a reload of the same key keeps the rows in place.
 */
export default function useIsStale(data, key) {
  const [loaded, setLoaded] = useState({ data: null, key: null });
  const next = trackLoaded(loaded, data, key);
  if (next !== loaded) setLoaded(next);
  return isStale(next, data, key);
}
