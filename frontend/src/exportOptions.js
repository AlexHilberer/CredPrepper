export const DEFAULT_EXPORT = { solutions: false, explanations: true, unverified: false, area: [], context: [], type: [], order: 'area', caseStudies: 'appendix', scenarios: 'inline' };

/** The dialog's options in the shape the API expects. */
export function exportBody(options) {
  return {
    solutions: options.solutions, explanations: options.explanations, unverified: options.unverified,
    area: options.area, context: options.context, type: options.type,
    order: options.order, case_studies: options.caseStudies, scenarios: options.scenarios,
  };
}

export const STATE_LABELS = { ready: 'Up to date', outdated: 'Outdated', building: 'Building', missing: 'Not built yet', failed: 'Failed' };

export function describeTime(isoText) {
  return isoText ? new Date(isoText).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' }) : '';
}
