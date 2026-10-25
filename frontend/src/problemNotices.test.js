import { describe, expect, it } from 'vitest';
import { acceptNotice, areaNotice } from './problemNotices.js';

const question = { number: 7, exam_code: 'AZ-104', problems: [{ id: 'no_area', label: 'No area' }] };

describe('problem notices', () => {
  it('names the question and the problem', () => {
    expect(areaNotice(question)).toBe('Question #7 of AZ-104 now has an area.');
    expect(acceptNotice(question, 'no_area', true)).toBe('Accepted: no area on question #7 of AZ-104.');
    expect(acceptNotice(question, 'no_area', false)).toBe('Reopened: no area on question #7 of AZ-104.');
  });

  it('does not throw for a problem that is already gone', () => {
    expect(acceptNotice(question, 'reveal_only', true)).toBe('Accepted: problem on question #7 of AZ-104.');
  });
});
