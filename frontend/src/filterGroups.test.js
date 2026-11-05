import { describe, expect, it } from 'vitest';
import { filterGroups, knownSelection, summarize } from './filterGroups.js';

const EXAM = {
  areas: [
    { id: 1, name: 'Compute', count: 5 },
    { id: 2, name: '', count: 2 },
  ],
  contexts: [
    { kind: 'none', count: 6 },
    { kind: 'scenario', count: 1 },
    { kind: 'case_study', count: 0 },
  ],
};

describe('filterGroups', () => {
  it('offers areas and kinds with something to choose', () => {
    const groups = filterGroups(EXAM);
    expect(groups.map(group => group.key)).toEqual(['area', 'context']);
    expect(groups[0].options[1].label).toBe('No area');
    expect(groups[1].options.map(option => option.value)).toEqual(['none', 'scenario']);
  });

  it('leaves out a group with a single choice', () => {
    expect(filterGroups({ areas: [{ id: 1, name: 'A', count: 1 }], contexts: [] })).toEqual([]);
  });
});

describe('summarize and knownSelection', () => {
  const groups = filterGroups(EXAM);

  it('names a single choice and counts several', () => {
    expect(summarize(groups, { area: ['1'], context: [] })).toBe('Compute');
    expect(summarize(groups, { area: ['1', '2'], context: ['scenario'] })).toBe('2 areas · Scenarios');
    expect(summarize(groups, { area: [], context: [] })).toBe('All questions');
  });

  it('does not throw on an unknown value', () => {
    expect(summarize(groups, { area: ['99'], context: ['bogus'] })).toBe('All questions');
    expect(summarize(groups, { area: ['1', '99'], context: [] })).toBe('Compute');
  });

  it('drops unknown values and missing keys', () => {
    expect(knownSelection(groups, { area: ['1', '99'] })).toEqual({ area: ['1'], context: [] });
  });
});
