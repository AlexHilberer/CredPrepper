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

  it('ignores switching the question type until something is filled in', () => {
    const initial = emptyDraft();
    const switched = { ...initial, type: 'dropdown' };
    expect(isDirty(initial, switched)).toBe(false);
    expect(isDirty(initial, { ...switched, stem: 'x' })).toBe(true);
    expect(isDirty(initial, { ...switched, dropdown: { ...initial.dropdown, template: 'x' } })).toBe(true);
  });

  it('is false again when the change is undone', () => {
    const initial = emptyDraft();
    expect(isDirty(initial, JSON.parse(JSON.stringify(initial)))).toBe(false);
  });
});
