import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createDebouncer } from './debounce.js';

describe('createDebouncer', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it('delivers only the last value after the quiet period', () => {
    const seen = [];
    const debouncer = createDebouncer(value => seen.push(value), 700);
    debouncer.call('a');
    vi.advanceTimersByTime(600);
    debouncer.call('b');
    vi.advanceTimersByTime(699);
    expect(seen).toEqual([]);
    vi.advanceTimersByTime(1);
    expect(seen).toEqual(['b']);
  });

  it('delivers nothing after cancel', () => {
    const seen = [];
    const debouncer = createDebouncer(value => seen.push(value), 100);
    debouncer.call('a');
    debouncer.cancel();
    vi.advanceTimersByTime(500);
    expect(seen).toEqual([]);
  });
});
