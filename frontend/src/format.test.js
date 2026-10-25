import { describe, expect, it } from 'vitest';
import { formatDate, formatDateTime, formatNumber, formatShortDay } from './format.js';

describe('format', () => {
  it('groups thousands', () => {
    expect(formatNumber(1234567)).toBe('1,234,567');
  });

  it('formats dates in one locale', () => {
    expect(formatShortDay('2026-03-02')).toBe('2 Mar');
    expect(formatDate('2026-03-02T10:00:00Z')).toMatch(/2026/);
    expect(formatDateTime('2026-03-02T10:00:00Z')).toMatch(/Mar 2026/);
  });

  it('returns an empty text for missing or invalid input', () => {
    expect(formatDate(null)).toBe('');
    expect(formatDateTime('')).toBe('');
    expect(formatDateTime('nonsense')).toBe('');
    expect(formatShortDay('nonsense')).toBe('');
  });
});
