import { describe, expect, it } from 'vitest';
import { emptyDraft } from '../../domain/question/draftConvert.js';
import { isDirty } from './draftDirty.js';

describe('isDirty', () => {
  it('is false for an equal draft, even a copy', () => {
    expect(isDirty(emptyDraft(), emptyDraft())).toBe(false);
  });

  it('is true after any change, nested ones included', () => {
    const initial = emptyDraft();
    expect(isDirty(initial, { ...initial, stem: 'x' })).toBe(true);
    expect(
      isDirty(initial, {
        ...initial,
        choices: initial.choices.map((choice, index) => (index === 1 ? { ...choice, isCorrect: true } : choice)),
      }),
    ).toBe(true);
  });

  it('is false again when the change is undone', () => {
    const initial = emptyDraft();
    expect(isDirty(initial, JSON.parse(JSON.stringify(initial)))).toBe(false);
  });
});
