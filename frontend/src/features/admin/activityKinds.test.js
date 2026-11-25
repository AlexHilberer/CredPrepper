import { describe, expect, it } from 'vitest';
import { DEFAULT_ACTIVITY_KINDS, groupByDay, toggleKind } from './activityKinds.js';

describe('toggleKind', () => {
  it('adds a kind in the order of the list and removes one', () => {
    expect(toggleKind(DEFAULT_ACTIVITY_KINDS, 'pdfs')).toEqual(['added', 'verified', 'import', 'flagged', 'pdfs']);
    expect(toggleKind(['added', 'pdfs'], 'verified')).toEqual(['added', 'verified', 'pdfs']);
    expect(toggleKind(['added', 'verified'], 'added')).toEqual(['verified']);
  });

  it('never turns the last kind off', () => {
    expect(toggleKind(['verified'], 'verified')).toEqual(['verified']);
  });
});

describe('groupByDay', () => {
  it('starts a group whenever the day changes', () => {
    const entries = [{ when: '2026-11-03T12:00' }, { when: '2026-11-03T08:00' }, { when: '2026-11-02T09:00' }];
    const groups = groupByDay(entries, when => when.slice(0, 10));
    expect(groups.map(group => [group.day, group.entries.length])).toEqual([
      ['2026-11-03', 2],
      ['2026-11-02', 1],
    ]);
  });
});
