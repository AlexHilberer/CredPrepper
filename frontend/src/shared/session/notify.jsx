import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useRef } from 'react';
import { dismissBanner, lifetimeOf, showBanner } from '../lib/notifications.js';

const NOOP = { show: () => {}, dismiss: () => {}, banners: [], newId: () => 0 };
const NotifyContext = createContext(NOOP);

/** Outside a provider (in tests) every call does nothing. */
export const useNotify = () => useContext(NotifyContext);

export function NotifyProvider({ children }) {
  const [banners, dispatch] = useReducer(
    (state, action) => (action.type === 'show' ? showBanner(state, action.banner) : dismissBanner(state, action.id)),
    [],
  );
  const timers = useRef(new Map());
  const counter = useRef(0);
  const dismiss = useCallback(id => {
    clearTimeout(timers.current.get(id));
    timers.current.delete(id);
    dispatch({ type: 'dismiss', id });
  }, []);
  const show = useCallback(
    banner => {
      const id = banner.id ?? `banner-${(counter.current += 1)}`;
      clearTimeout(timers.current.get(id));
      timers.current.delete(id);
      dispatch({ type: 'show', banner: { ...banner, id } });
      const lifetime = lifetimeOf(banner);
      if (lifetime)
        timers.current.set(
          id,
          setTimeout(() => dismiss(id), lifetime),
        );
      return id;
    },
    [dismiss],
  );
  const newId = useCallback(() => `banner-${(counter.current += 1)}`, []);
  useEffect(() => () => timers.current.forEach(clearTimeout), []);
  const value = useMemo(() => ({ show, dismiss, banners, newId }), [show, dismiss, banners, newId]);
  return <NotifyContext.Provider value={value}>{children}</NotifyContext.Provider>;
}
