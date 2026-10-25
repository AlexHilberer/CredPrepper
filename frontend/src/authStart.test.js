import { describe, expect, it } from 'vitest';
import { currentUserOrNull } from './authStart.js';

describe('currentUserOrNull', () => {
  it('treats 401 and 403 as signed out', () => {
    expect(currentUserOrNull({ status: 401 })).toBeNull();
    expect(currentUserOrNull({ status: 403 })).toBeNull();
  });

  it('rethrows server and network errors', () => {
    const failure = Object.assign(new Error('Server error'), { status: 500 });
    expect(() => currentUserOrNull(failure)).toThrow(failure);
    expect(() => currentUserOrNull(new TypeError('offline'))).toThrow('offline');
  });
});
