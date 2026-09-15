import { describe, expect, it } from 'vitest';
import { isSelected, toggleOption } from './filters.js';

const ALL = ['a', 'b', 'c'];

describe('filter selection', () => {
  it('treats an empty selection as everything selected', () => {
    expect(isSelected([], 'b')).toBe(true);
    expect(isSelected(['a'], 'b')).toBe(false);
  });

  it('unchecking one option from all keeps the others', () => {
    expect(toggleOption([], 'b', ALL)).toEqual(['a', 'c']);
  });

  it('checking the last missing option goes back to all', () => {
    expect(toggleOption(['a', 'c'], 'b', ALL)).toEqual([]);
  });

  it('never unchecks the last remaining option', () => {
    expect(toggleOption(['a'], 'a', ALL)).toEqual(['a']);
  });

  it('keeps options in their original order', () => {
    expect(toggleOption(['c'], 'a', ALL)).toEqual(['a', 'c']);
  });
});
