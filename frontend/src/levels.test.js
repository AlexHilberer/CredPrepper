import { describe, expect, it } from 'vitest';
import { groupByLevel, initialOpenKeys } from './levels.js';

const exam = (code, level, is_retired = false) => ({ code, level, is_retired });
const LEVELS = ['Fundamentals', 'Associate', 'Expert'];

describe('groupByLevel', () => {
  it('orders groups by the provider levels and hides empty ones', () => {
    const groups = groupByLevel([exam('AZ-104', 'Associate'), exam('AZ-900', 'Fundamentals'), exam('AZ-305', 'Associate')], LEVELS);
    expect(groups.map(group => [group.label, group.exams.length])).toEqual([['Fundamentals', 1], ['Associate', 2]]);
  });

  it('puts exams without a known level under Other and retired exams only under Retired', () => {
    const groups = groupByLevel([exam('A', ''), exam('B', 'Wizard'), exam('C', 'Expert', true), exam('D', 'Expert')], LEVELS);
    expect(groups.map(group => [group.label, group.exams.map(item => item.code)])).toEqual([['Expert', ['D']], ['Other', ['A', 'B']], ['Retired', ['C']]]);
  });

  it('shows everything under Other when the provider has no levels', () => {
    expect(groupByLevel([exam('A', 'Associate')], []).map(group => group.label)).toEqual(['Other']);
  });
});

describe('initialOpenKeys', () => {
  const groups = [{ key: 'level:A' }, { key: 'other' }];
  it('opens every group while searching', () => expect(initialOpenKeys(groups, null, true)).toEqual(['level:A', 'other']));
  it('opens the first group when nothing is remembered', () => expect(initialOpenKeys(groups, null, false)).toEqual(['level:A']));
  it('keeps a remembered choice, including all closed', () => {
    expect(initialOpenKeys(groups, ['other', 'gone'], false)).toEqual(['other']);
    expect(initialOpenKeys(groups, [], false)).toEqual([]);
  });
});
