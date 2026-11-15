import { describe, expect, it } from 'vitest';
import { paramValues, queryString } from './query.js';

describe('queryString', () => {
  it('writes values in order and repeats the key for arrays', () => {
    expect(queryString({ page: 2, area: ['1', 'none'], q: 'a b' })).toBe('?page=2&area=1&area=none&q=a+b');
  });

  it('skips empty, null, undefined and false values but keeps 0', () => {
    expect(queryString({ a: '', b: null, c: undefined, d: [], e: ['', 'x'], f: 0, g: false })).toBe('?e=x&f=0');
  });

  it('is empty when nothing is left', () => {
    expect(queryString({})).toBe('');
    expect(queryString({ a: '' })).toBe('');
  });
});

describe('paramValues', () => {
  it('lists the non-empty items of a value', () => {
    expect(paramValues('x')).toEqual(['x']);
    expect(paramValues(['a', '', 'b'])).toEqual(['a', 'b']);
    expect(paramValues(null)).toEqual([]);
  });
});
