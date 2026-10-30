import { useEffect, useState } from 'react';
import { createDebouncer } from './debounce.js';

/** The value as it was `delay` ms ago without a newer change. */
export default function useDebouncedValue(value, delay) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const debouncer = createDebouncer(setDebounced, delay);
    debouncer.call(value);
    return debouncer.cancel;
  }, [value, delay]);
  return debounced;
}
