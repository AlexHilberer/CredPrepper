import { describe, expect, it } from 'vitest';
import { isStale, trackLoaded } from './staleKey.js';

describe('trackLoaded', () => {
  it('keeps the key while the data is the same object', () => {
    const loaded = { data: { a: 1 }, key: 'one' };
    expect(trackLoaded(loaded, loaded.data, 'two')).toBe(loaded);
  });
  it('takes the current key when new data arrives', () => {
    expect(trackLoaded({ data: { a: 1 }, key: 'one' }, { a: 2 }, 'two')).toEqual({ data: { a: 2 }, key: 'two' });
  });
});

describe('isStale', () => {
  it('is stale when the query changed and the old data is still there', () => {
    expect(isStale({ data: {}, key: 'one' }, {}, 'two')).toBe(true);
  });
  it('is not stale for a refresh of the same query or before anything loaded', () => {
    expect(isStale({ data: {}, key: 'one' }, {}, 'one')).toBe(false);
    expect(isStale({ data: null, key: null }, null, 'one')).toBe(false);
  });
});
