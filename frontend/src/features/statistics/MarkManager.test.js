import { describe, expect, it } from 'vitest';
import { marksIn } from './MarkManager.jsx';

describe('marksIn', () => {
  it('counts the marks on questions with results in the mode', () => {
    const study = { marked: [1, 2, 3], stats: { 1: { cards: [1, 0, 0] }, 2: { exam: [0, 0, 1] } } };
    expect(marksIn(study, 'cards')).toBe(1);
    expect(marksIn(study, 'practice')).toBe(0);
  });
});
