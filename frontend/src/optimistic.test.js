import { describe, expect, it, vi } from 'vitest';
import { optimistically, withId, withoutId } from './optimistic.js';

describe('optimistically', () => {
  it('applies first, saves, and keeps the result when saving works', async () => {
    const steps = [];
    const result = await optimistically({
      apply: () => steps.push('apply'),
      revert: () => steps.push('revert'),
      save: async () => {
        steps.push('save');
        return 'saved';
      },
    });
    expect(result).toBe('saved');
    expect(steps).toEqual(['apply', 'save']);
  });

  it('shows the change before the save has finished', async () => {
    let finish;
    const apply = vi.fn();
    const pending = optimistically({
      apply,
      revert: vi.fn(),
      save: () =>
        new Promise(resolve => {
          finish = resolve;
        }),
    });
    expect(apply).toHaveBeenCalledOnce();
    finish('late');
    await expect(pending).resolves.toBe('late');
  });

  it('undoes the change and passes the error on when saving fails', async () => {
    const steps = [];
    const failure = new Error('409 changed by someone else');
    await expect(
      optimistically({
        apply: () => steps.push('apply'),
        revert: () => steps.push('revert'),
        save: async () => {
          throw failure;
        },
      }),
    ).rejects.toBe(failure);
    expect(steps).toEqual(['apply', 'revert']);
  });
});

describe('withId and withoutId', () => {
  it('return a new set and leave the old one alone', () => {
    const none = new Set();
    const one = withId(none, 'a');
    expect([none.size, one.has('a')]).toEqual([0, true]);
    expect(withoutId(one, 'a').size).toBe(0);
    expect(one.has('a')).toBe(true);
    expect(withoutId(one, 'missing').has('a')).toBe(true);
  });
});
