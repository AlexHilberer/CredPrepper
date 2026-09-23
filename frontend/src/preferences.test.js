import { describe, expect, it } from 'vitest';
import { exportDefaults, runnerSettings } from './preferences.js';

const PREFERENCES = { page_size: 10, verified_only: false, reveal_solutions: true, solutions: true, explanations: false, order: 'random', case_studies: 'appendix', scenarios: 'inline' };

describe('runnerSettings', () => {
  it('falls back to the saved practice defaults', () => {
    expect(runnerSettings(new URLSearchParams(''), PREFERENCES)).toEqual({ page: 1, pageSize: 10, isVerifiedOnly: false });
  });

  it('lets the URL override the defaults', () => {
    expect(runnerSettings(new URLSearchParams('page=3&size=50&verified=1'), PREFERENCES)).toEqual({ page: 3, pageSize: 50, isVerifiedOnly: true });
    expect(runnerSettings(new URLSearchParams('verified=0'), { ...PREFERENCES, verified_only: true }).isVerifiedOnly).toBe(false);
  });
});

describe('exportDefaults', () => {
  it('starts the export dialog from the saved export preferences', () => {
    expect(exportDefaults(PREFERENCES)).toEqual({
      solutions: true, explanations: false, unverified: false, area: [], context: [], type: [], order: 'random', caseStudies: 'appendix', scenarios: 'inline',
    });
  });
});
