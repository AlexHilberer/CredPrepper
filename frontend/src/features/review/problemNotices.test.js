import { describe, expect, it } from 'vitest';
import { acceptNotice, areaNotice, isProblemFilterEmpty, leavesOpenList } from './problemNotices.js';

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

describe('leavesOpenList', () => {
  const both = {
    problems: [
      { id: 'no_area', accepted: false },
      { id: 'reveal_only', accepted: false },
    ],
  };

  it('is true only when the resolved problem was the last open one', () => {
    expect(leavesOpenList(both, 'no_area')).toBe(false);
    expect(leavesOpenList({ problems: [{ id: 'no_area', accepted: false }] }, 'no_area')).toBe(true);
    expect(
      leavesOpenList(
        {
          problems: [
            { id: 'no_area', accepted: false },
            { id: 'reveal_only', accepted: true },
          ],
        },
        'no_area',
      ),
    ).toBe(true);
  });
});

describe('isProblemFilterEmpty', () => {
  it('only empties the filter of the open list', () => {
    expect(isProblemFilterEmpty('no_area', 'open', { other: 2 })).toBe(true);
    expect(isProblemFilterEmpty('no_area', 'accepted', { other: 2 })).toBe(false);
    expect(isProblemFilterEmpty('no_area', 'open', { no_area: 1 })).toBe(false);
    expect(isProblemFilterEmpty('', 'open', {})).toBe(false);
    expect(isProblemFilterEmpty('no_area', 'open', undefined)).toBe(false);
  });
});
