import { describe, expect, it } from 'vitest';
import { DEFAULT_ACTIVITY_KINDS, toggleKind } from './activityKinds.js';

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
