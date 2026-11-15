import { describe, expect, it } from 'vitest';
import { continueUrl, describeProgress } from './progress.js';

describe('describeProgress', () => {
  it('rounds the shares of questions done and correct', () => {
    expect(describeProgress({ total: 3, answered: 1, correct: 1 })).toEqual({ percentDone: 33, percentCorrect: 100 });
  });

  it('does not divide by zero', () => {
    expect(describeProgress({ total: 0, answered: 0, correct: 0 })).toEqual({ percentDone: 0, percentCorrect: 0 });
    expect(describeProgress({ total: 10, answered: 0, correct: 0 }).percentCorrect).toBe(0);
  });
});

describe('continueUrl', () => {
  it('focuses the first unanswered question', () => {
    expect(continueUrl('/a/b/questions', { resume_page: 2, resume_number: 14 })).toBe('/a/b/questions?page=2&focus=14');
  });

  it('leaves focus out when everything is answered', () => {
    expect(continueUrl('/a/b/questions', { resume_page: 1, resume_number: null })).toBe('/a/b/questions?page=1');
  });
});
