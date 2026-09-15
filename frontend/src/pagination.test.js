import { describe, expect, it } from 'vitest';
import { GAP, pageNumbers } from './pagination.js';

describe('pageNumbers', () => {
  it('shows all pages when there are few', () => {
    expect(pageNumbers(1, 1)).toEqual([1]);
    expect(pageNumbers(2, 3)).toEqual([1, 2, 3]);
  });

  it('shows first, last and neighbours with gaps in between', () => {
    expect(pageNumbers(10, 19)).toEqual([1, GAP, 9, 10, 11, GAP, 19]);
    expect(pageNumbers(1, 19)).toEqual([1, 2, GAP, 19]);
    expect(pageNumbers(19, 19)).toEqual([1, GAP, 18, 19]);
  });
});
