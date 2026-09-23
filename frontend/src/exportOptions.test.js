import { describe, expect, it } from 'vitest';
import { DEFAULT_EXPORT, exportUrl, filenameFrom } from './exportOptions.js';

describe('exportUrl', () => {
  it('encodes the defaults', () => {
    expect(exportUrl('microsoft', 'az-104', DEFAULT_EXPORT)).toBe('/export/microsoft/az-104.pdf?solutions=0&explanations=1&unverified=0&order=area&case_studies=appendix&scenarios=inline');
  });

  it('repeats filter values and adds the seed only for random order', () => {
    const url = exportUrl('google', 'pca', { ...DEFAULT_EXPORT, solutions: true, area: ['3', '5'], context: ['case_study'], type: ['dropdown'], order: 'random', seed: 42 });
    expect(url).toBe('/export/google/pca.pdf?solutions=1&explanations=1&unverified=0&order=random&case_studies=appendix&scenarios=inline&area=3&area=5&context=case_study&type=dropdown&seed=42');
    expect(exportUrl('google', 'pca', { ...DEFAULT_EXPORT, seed: 42 })).not.toContain('seed');
  });
});

describe('filenameFrom', () => {
  it('reads the attachment name or falls back', () => {
    expect(filenameFrom('attachment; filename="AZ-104_questions_2026-10-30.pdf"', 'x.pdf')).toBe('AZ-104_questions_2026-10-30.pdf');
    expect(filenameFrom(null, 'x.pdf')).toBe('x.pdf');
  });
});

describe('case study and scenario placement', () => {
  it('places each kind independently', () => {
    const url = exportUrl('google', 'pca', { ...DEFAULT_EXPORT, caseStudies: 'inline', scenarios: 'appendix' });
    expect(url).toContain('case_studies=inline&scenarios=appendix');
  });
});
