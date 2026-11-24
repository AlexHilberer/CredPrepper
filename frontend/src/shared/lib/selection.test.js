import { describe, expect, it } from 'vitest';
import {
  canSelectAll,
  filterOptions,
  groupOptions,
  isChecked,
  selectAll,
  summarize,
  toggleValue,
  moveActive,
} from './selection.js';

const options = [
  { value: 'a', label: 'AZ-900 · Fundamentals', keywords: 'Microsoft', group: 'Microsoft' },
  { value: 'b', label: 'Cloud Practitioner', keywords: 'Amazon', group: 'Amazon' },
  { value: 'c', label: 'AZ-104 · Administrator', group: 'Microsoft' },
];
const all = ['a', 'b', 'c'];

describe('filterOptions', () => {
  it('matches label and keywords, ignoring case', () => {
    expect(filterOptions(options, 'amazon').map(o => o.value)).toEqual(['b']);
    expect(filterOptions(options, 'FUNDAMENTALS').map(o => o.value)).toEqual(['a']);
  });
  it('puts label starts first and returns all for a blank query', () => {
    expect(filterOptions(options, 'az104').map(o => o.value)).toEqual(['c']);
    expect(filterOptions(options, 'admin ')).toHaveLength(1);
    expect(filterOptions(options, '  ')).toBe(options);
  });
  it('ranks prefix matches first', () => {
    const list = [
      { value: 'x', label: 'The cloud' },
      { value: 'y', label: 'Cloud basics' },
    ];
    expect(filterOptions(list, 'cloud').map(o => o.value)).toEqual(['y', 'x']);
  });
});

describe('groupOptions', () => {
  it('groups in order of first appearance', () => {
    expect(groupOptions(options).map(g => [g.group, g.options.length])).toEqual([
      ['Microsoft', 2],
      ['Amazon', 1],
    ]);
    expect(groupOptions([{ value: 'x', label: 'X' }])[0].group).toBe('');
  });
});

describe('toggleValue with empty meaning all', () => {
  it('toggles a value in a subset', () => {
    expect(toggleValue(['a'], 'b', all)).toEqual(['a', 'b']);
    expect(toggleValue(['a', 'b'], 'b', all)).toEqual(['a']);
    expect(toggleValue(['a', 'b'], 'c', all)).toEqual([]);
  });
  it('selects the rest when one of all is unchecked, and resets on all', () => {
    expect(toggleValue([], 'b', all)).toEqual(['a', 'c']);
    expect(toggleValue(['a', 'c'], 'b', all)).toEqual([]);
    expect(toggleValue(['a'], 'a', all)).toEqual(['a']);
  });
  it('reports checked state', () => {
    expect(isChecked([], 'a')).toBe(true);
    expect(isChecked(['b'], 'a')).toBe(false);
  });
});

describe('toggleValue with empty meaning none', () => {
  it('adds and removes freely, keeping option order', () => {
    expect(toggleValue([], 'c', all, false)).toEqual(['c']);
    expect(toggleValue(['c'], 'a', all, false)).toEqual(['a', 'c']);
    expect(toggleValue(['a'], 'a', all, false)).toEqual([]);
    expect(isChecked([], 'a', false)).toBe(false);
  });
});

describe('select all', () => {
  it('resets or fills depending on the mode', () => {
    expect(selectAll(all)).toEqual([]);
    expect(selectAll(all, false)).toEqual(all);
    expect(canSelectAll([], all)).toBe(false);
    expect(canSelectAll(['a'], all)).toBe(true);
    expect(canSelectAll(all, all, false)).toBe(false);
    expect(canSelectAll([], all, false)).toBe(true);
  });
});

describe('summarize', () => {
  const base = { options, multiple: true };
  it('describes single selection', () => {
    expect(summarize({ options, value: '', allLabel: 'All exams' })).toBe('All exams');
    expect(summarize({ options, value: '', placeholder: 'Pick' })).toBe('Pick');
    expect(summarize({ options, value: 'b' })).toBe('Cloud Practitioner');
    expect(summarize({ options, value: 'zz' })).toBe('zz');
  });
  it('describes multiple selection', () => {
    expect(summarize({ ...base, value: [], summaryUnit: 'areas' })).toBe('All areas');
    expect(summarize({ ...base, value: [], allLabel: 'Everything' })).toBe('Everything');
    expect(summarize({ ...base, value: [], emptyMeansAll: false })).toBe('None selected');
    expect(summarize({ ...base, value: ['b'], summaryUnit: 'areas' })).toBe('Cloud Practitioner');
    expect(summarize({ ...base, value: ['a', 'b', 'c'], summaryUnit: 'areas' })).toBe('3 areas');
    expect(summarize({ ...base, value: ['a', 'b'] })).toBe('AZ-900 · Fundamentals, Cloud Practitioner');
    expect(summarize({ ...base, value: ['a', 'b', 'c', 'd'] })).toBe(
      'AZ-900 · Fundamentals, Cloud Practitioner +2 more',
    );
  });
});

describe('moveActive', () => {
  it('moves one row with the arrows and stops at the ends', () => {
    expect(moveActive(-1, 'ArrowDown', 3)).toBe(0);
    expect(moveActive(0, 'ArrowDown', 3)).toBe(1);
    expect(moveActive(2, 'ArrowDown', 3)).toBe(2);
    expect(moveActive(2, 'ArrowUp', 3)).toBe(1);
  });

  it('goes back to the search field from the first row, or stays on it without one', () => {
    expect(moveActive(0, 'ArrowUp', 3)).toBe(-1);
    expect(moveActive(0, 'ArrowUp', 3, false)).toBe(0);
  });

  it('jumps with Home and End, ignores other keys and handles an empty list', () => {
    expect(moveActive(1, 'Home', 4)).toBe(0);
    expect(moveActive(1, 'End', 4)).toBe(3);
    expect(moveActive(1, 'a', 4)).toBe(1);
    expect(moveActive(0, 'ArrowDown', 0)).toBe(-1);
  });
});
