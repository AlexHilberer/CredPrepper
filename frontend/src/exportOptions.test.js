import { describe, expect, it } from 'vitest';
import { DEFAULT_EXPORT, describeTime, exportBody } from './exportOptions.js';

describe('exportBody', () => {
  it('maps the dialog options to the API names', () => {
    expect(exportBody(DEFAULT_EXPORT)).toEqual({
      solutions: false, explanations: true, unverified: false, area: [], context: [], type: [], order: 'area', case_studies: 'appendix', scenarios: 'inline',
    });
  });

  it('places case studies and scenarios independently', () => {
    expect(exportBody({ ...DEFAULT_EXPORT, caseStudies: 'inline', scenarios: 'appendix' })).toMatchObject({ case_studies: 'inline', scenarios: 'appendix' });
  });
});

describe('describeTime', () => {
  it('is empty without a time', () => {
    expect(describeTime('')).toBe('');
    expect(describeTime(null)).toBe('');
  });
});
