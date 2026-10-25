import { useCallback, useState } from 'react';
import { attempt } from './action.js';

const callTask = task => task();

/** Wraps an async function (default: `run(task)` calls a task) so a failure becomes `error` instead of an unhandled rejection; `run` resolves to true when it worked. */
export default function useAction(action = callTask) {
  const [state, setState] = useState({ isBusy: false, error: null });
  const run = useCallback(async (...args) => {
    setState({ isBusy: true, error: null });
    const result = await attempt(() => action(...args));
    setState({ isBusy: false, error: result.ok ? null : result.error });
    return result.ok;
  }, [action]);
  const clearError = useCallback(() => setState(current => ({ ...current, error: null })), []);
  return { run, clearError, ...state };
}
