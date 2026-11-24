import { describe, expect, it } from 'vitest';
import { describeProgress } from './practiceProgress.js';

describe('describeProgress', () => {
  it('rounds the shares of questions done and correct', () => {
    expect(describeProgress({ total: 3, answered: 1, correct: 1 })).toEqual({ percentDone: 33, percentCorrect: 100 });
  });

  it('does not divide by zero', () => {
    expect(describeProgress({ total: 0, answered: 0, correct: 0 })).toEqual({ percentDone: 0, percentCorrect: 0 });
    expect(describeProgress({ total: 10, answered: 0, correct: 0 }).percentCorrect).toBe(0);
  });
});
