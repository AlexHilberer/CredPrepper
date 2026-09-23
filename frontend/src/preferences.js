import { DEFAULT_EXPORT } from './exportOptions.js';

/** Page, page size and verified-only for the runner: explicit URL values win over saved defaults. */
export function runnerSettings(searchParams, preferences) {
  const verified = searchParams.get('verified');
  return {
    page: Number(searchParams.get('page')) || 1,
    pageSize: Number(searchParams.get('size')) || preferences.page_size,
    isVerifiedOnly: verified === null ? preferences.verified_only : verified === '1',
  };
}

export function exportDefaults(preferences) {
  return {
    ...DEFAULT_EXPORT,
    solutions: preferences.solutions,
    explanations: preferences.explanations,
    order: preferences.order,
    caseStudies: preferences.case_studies,
    scenarios: preferences.scenarios,
  };
}
