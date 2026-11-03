export const THEME_CHOICES = ['auto', 'dark', 'light'];

/** The saved choice, or auto (follow the browser or the system) when nothing valid was saved. */
export const choiceFrom = value => (THEME_CHOICES.includes(value) ? value : 'auto');

/** The theme to show: the explicit choice, or the system's preference when the choice is auto. */
export const resolveTheme = (choice, prefersLight) => (choice === 'light' || (choice === 'auto' && prefersLight) ? 'light' : 'dark');

export const LIGHT_QUERY = '(prefers-color-scheme: light)';
