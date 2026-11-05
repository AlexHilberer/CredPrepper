import { describe, expect, it } from 'vitest';
import { attempt, errorMessage } from './action.js';

describe('errorMessage', () => {
  it('uses the message, with a fallback for empty ones', () => {
    expect(errorMessage(new Error('Nope'))).toBe('Nope');
    expect(errorMessage(new Error(''))).toMatch(/went wrong/);
    expect(errorMessage(undefined)).toMatch(/went wrong/);
    expect(errorMessage('plain')).toBe('plain');
  });
});

describe('attempt', () => {
  it('returns the value of a task that works', async () => {
    expect(await attempt(async () => 3)).toEqual({ ok: true, value: 3 });
  });

  it('turns a rejection into an error result', async () => {
    const result = await attempt(async () => {
      throw new Error('Broken');
    });
    expect(result.ok).toBe(false);
    expect(result.error.message).toBe('Broken');
  });

  it('also catches a synchronous throw', async () => {
    const result = await attempt(() => {
      throw new TypeError('');
    });
    expect(result.ok).toBe(false);
    expect(result.error.message).toMatch(/went wrong/);
  });
});
