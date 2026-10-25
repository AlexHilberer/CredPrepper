import { describe, expect, it } from 'vitest';
import { createLatest } from './latest.js';

describe('createLatest', () => {
  it('only the newest request stays current', () => {
    const latest = createLatest();
    const first = latest.begin();
    const second = latest.begin();
    expect(first()).toBe(false);
    expect(second()).toBe(true);
  });

  it('cancel makes every request stale', () => {
    const latest = createLatest();
    const check = latest.begin();
    latest.cancel();
    expect(check()).toBe(false);
  });
});
