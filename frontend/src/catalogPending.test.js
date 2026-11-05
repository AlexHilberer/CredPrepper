import { describe, expect, it } from 'vitest';
import { mergeChange } from './catalogPending.js';

const exam = { slug: 'az-900', level: null, is_retired: false };

describe('mergeChange', () => {
  it('records a real change and drops one that is undone', () => {
    const changed = mergeChange({}, exam, { is_retired: true });
    expect(changed).toEqual({ 'az-900': { is_retired: true } });
    expect(mergeChange(changed, exam, { is_retired: false })).toEqual({});
  });

  it('does not count Other as a change for an exam without a level', () => {
    expect(mergeChange({}, exam, { level: '' })).toEqual({});
    expect(mergeChange({}, exam, { level: 'Expert' })).toEqual({ 'az-900': { level: 'Expert' } });
  });

  it('keeps the changes of other exams', () => {
    expect(mergeChange({ other: { level: 'A' } }, exam, { is_retired: true })).toEqual({
      other: { level: 'A' },
      'az-900': { is_retired: true },
    });
  });
});
