import { describe, expect, it } from 'vitest';
import { loaderReady } from './loaderReady.js';

describe('loaderReady', () => {
  it('waits for the sign-in everywhere', () => {
    expect(loaderReady({ isSettled: false, pathname: '/', startDataReady: true })).toBe(false);
    expect(loaderReady({ isSettled: false, pathname: '/import', startDataReady: true })).toBe(false);
  });

  it('also waits for the start page data on the start page only', () => {
    expect(loaderReady({ isSettled: true, pathname: '/', startDataReady: false })).toBe(false);
    expect(loaderReady({ isSettled: true, pathname: '/', startDataReady: true })).toBe(true);
    expect(loaderReady({ isSettled: true, pathname: '/microsoft/az-900', startDataReady: false })).toBe(true);
  });
});
