import { describe, expect, it } from 'vitest';
import { parseRetired, runnerQuery, runnerSettings } from './preferences.js';

const PREFERENCES = { page_size: 10, verified_only: false, reveal_solutions: true };

describe('runnerSettings', () => {
  it('falls back to the saved practice defaults', () => {
    expect(runnerSettings(new URLSearchParams(''), PREFERENCES)).toEqual({ page: 1, pageSize: 10, isVerifiedOnly: false });
  });

  it('lets the URL override the defaults', () => {
    expect(runnerSettings(new URLSearchParams('page=3&size=50&verified=1'), PREFERENCES)).toEqual({ page: 3, pageSize: 50, isVerifiedOnly: true });
    expect(runnerSettings(new URLSearchParams('verified=0'), { ...PREFERENCES, verified_only: true }).isVerifiedOnly).toBe(false);
  });

  it('ignores invalid page and size values', () => {
    expect(runnerSettings(new URLSearchParams('page=0&size=7'), PREFERENCES)).toMatchObject({ page: 1, pageSize: 10 });
    expect(runnerSettings(new URLSearchParams('page=abc&size=-5'), { ...PREFERENCES, page_size: 25 })).toMatchObject({ page: 1, pageSize: 25 });
  });
});

describe('runnerQuery', () => {
  it('writes page, size and the filters', () => {
    const query = runnerQuery({ page: 2, size: 25, filters: { area: ['1', '3'], context: ['scenario'] }, verifiedOnly: false, retired: 'hide' }, PREFERENCES);
    expect(query.toString()).toBe('page=2&size=25&area=1&area=3&context=scenario');
  });

  it('only writes verified and retired when they differ from the defaults', () => {
    const query = runnerQuery({ page: 1, size: 10, filters: { area: [], context: [] }, verifiedOnly: true, retired: 'only' }, PREFERENCES);
    expect(query.toString()).toBe('page=1&size=10&verified=1&retired=only');
  });
});

describe('parseRetired', () => {
  it('accepts show and only, everything else hides', () => {
    expect([parseRetired('show'), parseRetired('only'), parseRetired('x'), parseRetired(null)]).toEqual(['show', 'only', 'hide', 'hide']);
  });
});
