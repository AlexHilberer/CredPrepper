import { describe, expect, it } from 'vitest';
import { failedState, loadingState, succeededState } from './fetchState.js';

describe('fetch state', () => {
  it('keeps the last good data when a refresh fails and shows the error', () => {
    const good = succeededState({ rows: 3 });
    const failed = failedState(loadingState(good), new Error('Request failed (504)'));
    expect(failed.data).toEqual({ rows: 3 });
    expect(failed.error.message).toBe('Request failed (504)');
    expect(failed.isLoading).toBe(false);
  });

  it('clears the error when a new request starts and when it succeeds', () => {
    const failed = failedState(succeededState(1), new Error('x'));
    expect(loadingState(failed).error).toBeNull();
    expect(succeededState(2)).toEqual({ data: 2, error: null, isLoading: false });
  });
});
