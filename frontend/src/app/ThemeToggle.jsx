import useTheme from '../shared/hooks/useTheme.js';

const THEMES = [
  ['dark', 'Dark'],
  ['light', 'Light'],
];

/** Dark or light for this person; following the system setting (auto) is chosen in Settings. */
export default function ThemeToggle() {
  const { theme, select } = useTheme();
  return (
    <div className="theme-toggle" role="group" aria-label="Color theme">
      {THEMES.map(([name, label]) => (
        <button
          key={name}
          type="button"
          className={theme === name ? 'is-active' : ''}
          aria-pressed={theme === name}
          onClick={() => select(name)}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
