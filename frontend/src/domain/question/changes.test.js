import { describe, expect, it } from 'vitest';
import { changedFields, previousVersion } from './changes.js';

const base = {
  stem: 'Which?',
  explanation: 'Because.',
  answer_text: '',
  payload: { choices: [{ label: 'A', text: 'x' }], answers: ['A'] },
};

describe('changedFields', () => {
  it('is empty for alike versions', () => expect(changedFields(base, { ...base })).toEqual([]));

  it('names what changed', () => {
    const after = { ...base, stem: 'Which one?', explanation: 'Other.', payload: { ...base.payload, answers: ['B'] } };
    expect(changedFields(base, after)).toEqual(['Question text', 'Correct answer', 'Explanation']);
  });

  it('tells options from the correct answer', () => {
    const after = { ...base, payload: { ...base.payload, choices: [{ label: 'A', text: 'y' }] } };
    expect(changedFields(base, after)).toEqual(['Options']);
  });
});

describe('previousVersion', () => {
  it('shows the stored version read-only with its own status', () => {
    const question = {
      ...base,
      status: 'Unverified',
      can_verify: true,
      previous: { ...base, stem: 'Old?', status: 'Verified' },
    };
    expect(previousVersion(question)).toMatchObject({
      stem: 'Old?',
      status: 'Verified',
      can_verify: false,
      can_edit: false,
    });
  });
});
