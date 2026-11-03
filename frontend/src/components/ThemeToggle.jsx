import { useEffect, useState } from 'react';
import { choiceFrom, LIGHT_QUERY, resolveTheme, THEME_CHOICES } from '../theme.js';

const LABELS = { auto: 'Auto', dark: 'Dark', light: 'Light' };

function savedChoice() {
  try {
    return choiceFrom(localStorage.getItem('theme'));
  } catch {
    return 'auto';
  }
}

/** Auto follows the browser or system setting (also when it changes while the page is open); Dark and Light are explicit and remembered. */
export default function ThemeToggle() {
  const [choice, setChoice] = useState(savedChoice);

  useEffect(() => {
    const query = window.matchMedia(LIGHT_QUERY);
    const apply = () => { document.documentElement.dataset.theme = resolveTheme(choice, query.matches); };
    apply();
    if (choice !== 'auto') return undefined;
    query.addEventListener('change', apply);
    return () => query.removeEventListener('change', apply);
  }, [choice]);

  function select(next) {
    try {
      if (next === 'auto') localStorage.removeItem('theme');
      else localStorage.setItem('theme', next);
    } catch {
      // Storage can be blocked; the choice still applies for this visit.
    }
    setChoice(next);
  }

  return (
    <div className="theme-toggle" role="group" aria-label="Color theme">
      {THEME_CHOICES.map(name => (
        <button key={name} type="button" className={choice === name ? 'is-active' : ''} aria-pressed={choice === name} onClick={() => select(name)}>
          {LABELS[name]}
        </button>
      ))}
    </div>
  );
}
