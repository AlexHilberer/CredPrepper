import { describe, expect, it } from 'vitest';
import { readOnlyQuestion } from './readOnly.js';

describe('readOnlyQuestion', () => {
  it('turns every action off and keeps the rest', () => {
    const question = { id: 'q1', number: 3, can_edit: true, can_delete: true, can_verify: true };
    expect(readOnlyQuestion(question)).toEqual({
      id: 'q1',
      number: 3,
      can_edit: false,
      can_delete: false,
      can_verify: false,
    });
    expect(question.can_edit).toBe(true);
  });
});
