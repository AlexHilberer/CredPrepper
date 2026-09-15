import { describe, expect, it } from 'vitest';
import { matchesSearch, searchExams } from './search.js';

describe('matchesSearch', () => {
  it('ignores dashes, spaces and case in exam codes', () => {
    expect(matchesSearch('ai 900', 'AI-900 Azure AI Fundamentals')).toBe(true);
    expect(matchesSearch('ai900', 'AI-900 Azure AI Fundamentals')).toBe(true);
    expect(matchesSearch('AI-900', 'AI-900 Azure AI Fundamentals')).toBe(true);
  });

  it('matches words in any order', () => {
    expect(matchesSearch('architect cloud', 'Professional Cloud Architect')).toBe(true);
  });

  it('requires every word to match', () => {
    expect(matchesSearch('ai 104', 'AI-900 Azure AI Fundamentals')).toBe(false);
  });

  it('matches everything for an empty query', () => {
    expect(matchesSearch('  ', 'anything')).toBe(true);
  });
});

describe('searchExams', () => {
  const exams = [
    { code: 'AZ-305', title: 'Designing Azure Infrastructure Solutions mentioning az 104', provider_name: 'Microsoft' },
    { code: 'AZ-104', title: 'Microsoft Azure Administrator', provider_name: 'Microsoft' },
  ];

  it('lists exams whose code matches first', () => {
    expect(searchExams(exams, 'az 104').map(exam => exam.code)).toEqual(['AZ-104', 'AZ-305']);
  });
});
