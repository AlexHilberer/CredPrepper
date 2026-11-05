import { describe, expect, it } from 'vitest';
import { pollUntil } from './polling.js';

function clock() {
  let time = 0;
  return {
    now: () => time,
    sleep: async milliseconds => {
      time += milliseconds;
    },
  };
}

describe('pollUntil', () => {
  it('returns the first result and keeps asking through failures', async () => {
    let calls = 0;
    const check = async () => {
      calls += 1;
      if (calls < 3) throw new Error('504');
      return calls === 3 ? null : 'done';
    };
    expect(await pollUntil(check, clock())).toBe('done');
    expect(calls).toBe(4);
  });

  it('gives up after the timeout', async () => {
    let calls = 0;
    expect(
      await pollUntil(
        async () => {
          calls += 1;
          return null;
        },
        { ...clock(), timeoutMs: 10_000, retryMs: 3000 },
      ),
    ).toBeNull();
    expect(calls).toBe(5);
  });

  it('stops once the caller cancels', async () => {
    let calls = 0;
    expect(
      await pollUntil(
        async () => {
          calls += 1;
          return null;
        },
        { ...clock(), isCancelled: () => calls >= 2 },
      ),
    ).toBeNull();
    expect(calls).toBe(2);
  });
});
