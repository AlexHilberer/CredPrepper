import { useCallback, useState } from 'react';

/** A number that goes up on every `bump()`, for children that reload when something else changed. */
export default function useCounter() {
  const [count, setCount] = useState(0);
  return [count, useCallback(() => setCount(current => current + 1), [])];
}
