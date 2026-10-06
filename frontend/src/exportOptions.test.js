import { describe, expect, it } from 'vitest';
import { countStates, describeTime, findVariant, placementNotes } from './exportOptions.js';

describe('placementNotes', () => {
  it('names the placement of each kind the exam has', () => {
    expect(placementNotes({ case_studies: 'inline', scenarios: 'appendix' })).toEqual(['Case studies with each question', 'Scenarios in an appendix']);
  });

  it('leaves out kinds the exam does not have', () => {
    expect(placementNotes({ case_studies: null, scenarios: 'inline' })).toEqual(['Scenarios with each question']);
    expect(placementNotes({ case_studies: null, scenarios: null })).toEqual([]);
  });
});

describe('countStates', () => {
  it('counts the variants per state', () => {
    expect(countStates([{ state: 'ready' }, { state: 'outdated' }, { state: 'ready' }])).toEqual({ ready: 2, outdated: 1, building: 0, missing: 0, failed: 0 });
  });
});

describe('describeTime', () => {
  it('is empty without a time', () => {
    expect(describeTime('')).toBe('');
    expect(describeTime(null)).toBe('');
  });
});

describe('findVariant', () => {
  const variants = [
    { key: 'a', content: 'questions', case_studies: 'appendix', scenarios: null },
    { key: 'b', content: 'questions', case_studies: 'inline', scenarios: null },
    { key: 'c', content: 'explained', case_studies: 'appendix', scenarios: null },
  ];
  const choice = { solutions: false, explanations: true, caseStudies: 'appendix', scenarios: 'inline' };

  it('maps the toggles to the content variant', () => {
    expect(findVariant(variants, choice).key).toBe('a');
    expect(findVariant(variants, { ...choice, solutions: true }).key).toBe('c');
    expect(findVariant(variants, { ...choice, solutions: true, explanations: false })).toBeUndefined();
  });

  it('matches only the placements the exam has', () => {
    expect(findVariant(variants, { ...choice, caseStudies: 'inline' }).key).toBe('b');
    expect(findVariant(variants, { ...choice, scenarios: 'appendix' }).key).toBe('a');
  });
});
