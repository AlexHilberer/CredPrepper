import { useCallback, useEffect, useState } from 'react';
import { LIGHT_QUERY, readChoice, resolveTheme, THEME_EVENT, writeChoice } from '../lib/theme.js';

/**
 * The color theme: the person's choice (auto, dark or light) and the theme it comes to; every user
 * of the hook stays in step.
 */
export default function useTheme() {
  const [choice, setChoice] = useState(() => readChoice(localStorage));
  const [prefersLight, setPrefersLight] = useState(() => window.matchMedia(LIGHT_QUERY).matches);

  useEffect(() => {
    const query = window.matchMedia(LIGHT_QUERY);
    const follow = () => setPrefersLight(query.matches);
    query.addEventListener('change', follow);
    return () => query.removeEventListener('change', follow);
  }, []);

  useEffect(() => {
    const reread = () => setChoice(readChoice(localStorage));
    window.addEventListener(THEME_EVENT, reread);
    return () => window.removeEventListener(THEME_EVENT, reread);
  }, []);

  const theme = resolveTheme(choice, prefersLight);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  const select = useCallback(next => {
    writeChoice(localStorage, next);
    window.dispatchEvent(new Event(THEME_EVENT));
  }, []);

  return { choice, theme, select };
}
