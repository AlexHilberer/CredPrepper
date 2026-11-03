import { describe, expect, it } from 'vitest';
import { choiceFrom, resolveTheme } from './theme.js';

describe('theme', () => {
  it('reads a saved choice and falls back to auto for anything else', () => {
    expect(choiceFrom('dark')).toBe('dark');
    expect(choiceFrom('light')).toBe('light');
    for (const value of [null, undefined, '', 'blue', 'auto']) expect(choiceFrom(value)).toBe('auto');
  });

  it('follows the system only while the choice is auto', () => {
    expect(resolveTheme('auto', true)).toBe('light');
    expect(resolveTheme('auto', false)).toBe('dark');
    expect(resolveTheme('dark', true)).toBe('dark');
    expect(resolveTheme('light', false)).toBe('light');
  });
});
