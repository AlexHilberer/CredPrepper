import { describe, expect, it } from 'vitest';
import { clampPage, GAP, pageNumbers, parsePage, parsePageSize } from './pagination.js';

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

describe('parsePage', () => {
  it('accepts whole numbers from 1 and falls back to 1', () => {
    expect(parsePage('3')).toBe(3);
    for (const bad of [null, '', '0', '-2', '1.5', 'abc', 'NaN', 'Infinity'])
      expect(parsePage(bad), String(bad)).toBe(1);
  });
});

describe('parsePageSize', () => {
  it('only accepts the offered sizes', () => {
    expect(parsePageSize('25')).toBe(25);
    expect(parsePageSize('7', 5)).toBe(5);
    expect(parsePageSize(null, 50)).toBe(50);
    expect(parsePageSize('abc', 3)).toBe(10);
  });
});

describe('clampPage', () => {
  it('moves a page past the end to the last page', () => {
    expect(clampPage(9, 4)).toBe(4);
    expect(clampPage(2, 4)).toBe(2);
    expect(clampPage(3, 0)).toBe(1);
  });
});
