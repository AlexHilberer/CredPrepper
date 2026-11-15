import { describe, expect, it } from 'vitest';
import { maintainedExams } from './maintained.js';

const exams = [
  { slug: 'a', has_panels: true },
  { slug: 'b', has_panels: false },
  { slug: 'c', has_panels: true },
];
const slugs = list => list.map(exam => exam.slug);

describe('maintainedExams', () => {
  it('gives an admin every exam', () => {
    expect(slugs(maintainedExams(exams, { is_admin: true, maintained_exams: [] }))).toEqual(['a', 'b', 'c']);
  });

  it('gives a maintainer only their exams', () => {
    expect(slugs(maintainedExams(exams, { is_admin: false, maintained_exams: ['b', 'c'] }))).toEqual(['b', 'c']);
  });

  it('gives nothing without assignments', () => {
    expect(maintainedExams(exams, { is_admin: false })).toEqual([]);
  });

  it('applies the predicate on top', () => {
    const user = { is_admin: false, maintained_exams: ['a', 'b'] };
    expect(slugs(maintainedExams(exams, user, exam => exam.has_panels))).toEqual(['a']);
  });
});
