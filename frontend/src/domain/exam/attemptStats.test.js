import { describe, expect, it } from 'vitest';
import { averagePercent } from './attemptStats.js';

describe('averagePercent', () => {
  it('is the rounded mean over all attempts', () => {
    expect(averagePercent([{ percent: 55 }, { percent: 91 }, { percent: 66 }])).toBe(71);
    expect(averagePercent([{ percent: 70 }, { percent: 71 }])).toBe(71);
  });

  it('is null without attempts', () => {
    expect(averagePercent([])).toBeNull();
    expect(averagePercent(undefined)).toBeNull();
  });
});
