import { describe, expect, it } from 'vitest';
import {
  changesTarget,
  cleanAreas,
  choiceBody,
  choiceFromJob,
  emptyChoice,
  isChoiceReady,
  NEW_PROVIDER,
} from './examChoice.js';

describe('examChoice', () => {
  it('reads an existing exam and a proposed one with a proposed provider from a job', () => {
    expect(choiceFromJob({ exam: 'dp-700' })).toMatchObject({ mode: 'existing', exam: 'dp-700' });
    expect(
      choiceFromJob({ exam: null, new_exam: { provider_name: 'Acme', code: 'AC-1', title: 'Basics' } }),
    ).toMatchObject({ mode: 'new', provider: NEW_PROVIDER, providerName: 'Acme', code: 'AC-1' });
    expect(choiceFromJob({ exam: null, new_exam: { provider: 'microsoft', code: 'X', title: 'T' } })).toMatchObject({
      provider: 'microsoft',
      providerName: '',
    });
  });

  it('is ready only with everything the mode needs', () => {
    expect(isChoiceReady(emptyChoice())).toBe(false);
    expect(isChoiceReady({ ...emptyChoice(), exam: 'dp-700' })).toBe(true);
    const fresh = { ...emptyChoice(), mode: 'new', code: 'AC-1', title: 'Basics' };
    expect(isChoiceReady(fresh)).toBe(false);
    expect(isChoiceReady({ ...fresh, provider: 'microsoft' })).toBe(true);
    expect(isChoiceReady({ ...fresh, provider: NEW_PROVIDER, providerName: '  ' })).toBe(false);
    expect(isChoiceReady({ ...fresh, provider: NEW_PROVIDER, providerName: 'Acme' })).toBe(true);
  });

  it('sends either an exam, a provider or a proposed provider name', () => {
    expect(choiceBody({ ...emptyChoice(), exam: 'dp-700' })).toEqual({ exam: 'dp-700' });
    const fresh = { ...emptyChoice(), mode: 'new', code: ' AC-1 ', title: 'Basics' };
    expect(choiceBody({ ...fresh, provider: 'microsoft' })).toEqual({
      new_exam: { provider: 'microsoft', code: 'AC-1', title: 'Basics' },
    });
    expect(choiceBody({ ...fresh, provider: NEW_PROVIDER, providerName: ' Acme ' })).toEqual({
      new_exam: { provider_name: 'Acme', code: 'AC-1', title: 'Basics' },
    });
  });

  it('needs the areas of a new exam when asked to, as for a PDF', () => {
    const fresh = { ...emptyChoice(), mode: 'new', provider: 'microsoft', code: 'AZ-900', title: 'Azure Fundamentals' };
    expect(isChoiceReady(fresh)).toBe(true);
    expect(isChoiceReady(fresh, true)).toBe(false);
    expect(isChoiceReady({ ...fresh, areas: ['Describe cloud concepts'] }, true)).toBe(true);
    expect(isChoiceReady({ ...emptyChoice(), exam: 'dp-700' }, true)).toBe(true);
  });

  it('sends the listed areas, one per line, and reads them back from a job', () => {
    const fresh = {
      ...emptyChoice(),
      mode: 'new',
      provider: 'microsoft',
      code: 'AZ-900',
      title: 'Azure Fundamentals',
      areas: [' Describe cloud concepts ', '', 'Describe Azure architecture and services'],
    };
    expect(cleanAreas(fresh.areas)).toEqual(['Describe cloud concepts', 'Describe Azure architecture and services']);
    expect(choiceBody(fresh).new_exam.areas).toHaveLength(2);
    expect(choiceBody({ ...fresh, areas: ['  ', ''] }).new_exam).not.toHaveProperty('areas');
    expect(choiceFromJob({ exam: null, new_exam: { areas_given: ['A', 'B'] } }).areas).toEqual(['A', 'B']);
  });

  it('knows when the target exam changes', () => {
    expect(changesTarget({ mode: 'existing', exam: 'a' }, { exam: 'a' })).toBe(false);
    expect(changesTarget({ mode: 'existing', exam: 'b' }, { exam: 'a' })).toBe(true);
    expect(changesTarget({ mode: 'new' }, { exam: null })).toBe(false);
    expect(changesTarget({ mode: 'new' }, { exam: 'a' })).toBe(true);
  });
});
