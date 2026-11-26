import { describe, expect, it } from 'vitest';
import { boxAfter, memoryGroupOf, memoryOf, outcomeOf, percentOf, pickInOrder, pickNext } from './leitner.js';

describe('outcomeOf', () => {
  it('is good when everything is right, wrong when nothing is, else partial', () => {
    expect(
      [
        { correct: 1, total: 1 },
        { correct: 2, total: 3 },
        { correct: 0, total: 2 },
      ].map(outcomeOf),
    ).toEqual(['good', 'partial', 'wrong']);
  });
});

describe('boxAfter', () => {
  it('moves up on good, stays on partial and goes back to 1 on wrong (a new question starts in box 1)', () => {
    expect([0, 1, 2, 3, 4, 5].map(box => boxAfter(box, 'good'))).toEqual([2, 2, 3, 4, 5, 5]);
    expect([0, 1, 2, 3, 4, 5].map(box => boxAfter(box, 'partial'))).toEqual([1, 1, 2, 3, 4, 5]);
    expect([0, 1, 2, 3, 4, 5].map(box => boxAfter(box, 'wrong'))).toEqual([1, 1, 1, 1, 1, 1]);
  });
});

describe('memory', () => {
  it('names the group of a box and reads a question without a box as new', () => {
    expect([0, 1, 2, 3, 4, 5].map(memoryGroupOf)).toEqual(['new', 'poor', 'poor', 'medium', 'good', 'good']);
    expect(memoryOf({ 7: 3 }, 7)).toBe(3);
    expect(memoryOf({}, 8)).toBe(0);
  });
});

describe('pickNext', () => {
  const boxes = { 1: 1, 2: 5 };

  it('draws weak questions more often than strong ones', () => {
    // weights: question 1 in box 1 = 8, question 2 in box 5 = 0.5
    expect(pickNext([1, 2], boxes, () => 0.5)).toBe(1);
    expect(pickNext([1, 2], boxes, () => 0.99)).toBe(2);
  });

  it('weighs a marked question twice as much', () => {
    // box 5 weighs 0.5 and box 4 weighs 1; marking question 1 makes both weigh 1
    expect(pickNext([1, 2], { 1: 5, 2: 4 }, () => 0.4)).toBe(2);
    expect(pickNext([1, 2], { 1: 5, 2: 4 }, () => 0.4, null, [1])).toBe(1);
    expect(pickNext([1, 2], { 1: 5, 2: 4 }, () => 0.51, null, [1])).toBe(2);
  });

  it('never repeats the question just shown while another is left', () => {
    expect(pickNext([1, 2], boxes, () => 0, 1)).toBe(2);
    expect(pickNext([1], boxes, () => 0, 1)).toBe(1);
  });

  it('answers null for no questions and always returns one of the numbers', () => {
    expect(pickNext([], boxes)).toBeNull();
    const seen = new Set(Array.from({ length: 200 }, () => pickNext([1, 2, 3], boxes)));
    expect([...seen].every(number => [1, 2, 3].includes(number))).toBe(true);
  });
});

describe('pickInOrder', () => {
  it('goes on with the next question number and wraps around', () => {
    expect(pickInOrder([4, 7, 9])).toBe(4);
    expect(pickInOrder([4, 7, 9], 4)).toBe(7);
    expect(pickInOrder([4, 7, 9], 9)).toBe(4);
    expect(pickInOrder([4, 7, 9], 5)).toBe(4);
    expect(pickInOrder([])).toBeNull();
  });
});

describe('percentOf', () => {
  it('rounds to a whole percentage and is 0 without a total', () => {
    expect(percentOf(1, 3)).toBe(33);
    expect(percentOf(2, 3)).toBe(67);
    expect(percentOf(5, 0)).toBe(0);
  });
});
