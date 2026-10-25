import { useState } from 'react';

const THEMES = ['dark', 'light'];

export default function ThemeToggle() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || 'dark');

  function select(nextTheme) {
    document.documentElement.dataset.theme = nextTheme;
    try {
      localStorage.setItem('theme', nextTheme);
    } catch {
      // Storage can be blocked; the theme still applies for this visit.
    }
    setTheme(nextTheme);
  }

  return (
    <div className="theme-toggle" role="group" aria-label="Color theme">
      {THEMES.map(name => (
        <button key={name} type="button" className={theme === name ? 'is-active' : ''} aria-pressed={theme === name} onClick={() => select(name)}>
          {name === 'dark' ? 'Dark' : 'Light'}
        </button>
      ))}
    </div>
  );
}
