import { useCallback, useRef, useState } from 'react';
import { failureText, slowNotice } from '../lib/notifications.js';
import { useNotify } from '../session/notify.jsx';
import { attempt, fieldsOf } from './action.js';

const callTask = task => task();

/**
 * Wraps an async function (default: `run(task)` calls a task) so a failure becomes `error` instead
 * of an unhandled rejection (`fields` are its messages per form field, or `{ form }`); `run` resolves
 * to true when it worked.
 * `useAction(options, action)` also reports in a banner: `label` names what is being done (a
 * failure says "<label> failed: <reason>", a slow action says so after `slowAfter` ms, with
 * `slowText` as its wording or `slowAfter: null` for no notice) and `success` is the text (or a
 * function of the result) shown when it worked.
 */
export default function useAction(...args) {
  const [action, options] =
    typeof args[0] === 'object' && args[0] !== null ? [args[1] ?? callTask, args[0]] : [args[0] ?? callTask, {}];
  const [state, setState] = useState({ isBusy: false, error: null });
  const notify = useNotify();
  const latest = useRef({ options, notify, action });
  latest.current = { options, notify, action };
  const run = useCallback(async (...callArgs) => {
    const { options: current, notify: banners, action: perform } = latest.current;
    const isReported = Boolean(current.label || current.success);
    const id = isReported ? banners.newId() : null;
    let timer = null;
    const slow = slowNotice(current);
    if (slow) timer = setTimeout(() => banners.show({ id, tone: 'slow', text: slow.text }), slow.delay);
    setState({ isBusy: true, error: null });
    const result = await attempt(() => perform(...callArgs));
    clearTimeout(timer);
    if (isReported) {
      if (!result.ok) banners.show({ id, tone: 'error', text: failureText(current.label, result.error) });
      else if (current.success)
        banners.show({
          id,
          tone: 'success',
          text: typeof current.success === 'function' ? current.success(result.value) : current.success,
        });
      else banners.dismiss(id);
    }
    setState({ isBusy: false, error: result.ok ? null : result.error });
    return result.ok;
  }, []);
  const clearError = useCallback(() => setState(current => ({ ...current, error: null })), []);
  return { run, clearError, ...state, fields: fieldsOf(state.error) };
}
