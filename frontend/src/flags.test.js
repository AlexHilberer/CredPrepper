import { describe, expect, it } from 'vitest';
import { FLAG_KINDS, flagKindLabel, outcomeLabel, validateFlag, validateResolution } from './flags.js';

describe('validateFlag', () => {
  it('needs a kind and a reason, and the link is optional', () => {
    expect(validateFlag({ kind: 'retired', reason: 'The service was retired in March.', link: '' })).toEqual({});
    expect(validateFlag({ kind: '', reason: 'short', link: '' })).toEqual({
      kind: 'Choose what is wrong.',
      reason: 'Explain it in at least 10 characters.',
    });
  });
  it('accepts only web addresses as proof', () => {
    expect(
      validateFlag({ kind: 'retired', reason: 'long enough reason', link: 'https://learn.microsoft.com/x' }),
    ).toEqual({});
    expect(validateFlag({ kind: 'retired', reason: 'long enough reason', link: 'javascript:alert(1)' }).link).toMatch(
      /http/,
    );
  });
});

describe('validateResolution', () => {
  it('requires a note to deny but not to accept', () => {
    expect(validateResolution({ decision: 'accept', note: '' })).toEqual({});
    expect(validateResolution({ decision: 'deny', note: ' ' }).note).toMatch(/Explain why/);
    expect(validateResolution({ decision: 'deny', note: 'The docs still list this feature.' })).toEqual({});
  });
});

describe('outcomeLabel', () => {
  it('names what happened to the question', () => {
    expect(outcomeLabel({ status: 'accepted', retired_question: true })).toBe('Accepted, question retired');
    expect(outcomeLabel({ status: 'denied' })).toBe('Denied');
  });
});

describe('FLAG_KINDS', () => {
  it('offers retired, wrong answer and other, each with a hint', () => {
    expect(Object.keys(FLAG_KINDS)).toEqual(['retired', 'wrong_answer', 'other']);
    expect(Object.values(FLAG_KINDS).every(kind => kind.label && kind.hint)).toBe(true);
    expect(validateFlag({ kind: 'other', reason: 'The second choice has a typo.', link: '' })).toEqual({});
  });
});

describe('flagKindLabel', () => {
  it('names known kinds and shows unknown ones as they are', () => {
    expect(flagKindLabel('retired')).toBe('Retired');
    expect(flagKindLabel('something_new')).toBe('something_new');
  });
});
