import { describe, expect, it } from 'vitest';
import { groupByLevel, initialOpenKeys, withChoice } from './levels.js';

const exam = (code, level, is_retired = false) => ({ code, level, is_retired });
const LEVELS = ['Fundamentals', 'Associate', 'Expert'];

describe('groupByLevel', () => {
  it('orders groups by the provider levels and hides empty ones', () => {
    const groups = groupByLevel(
      [exam('AZ-104', 'Associate'), exam('AZ-900', 'Fundamentals'), exam('AZ-305', 'Associate')],
      LEVELS,
    );
    expect(groups.map(group => [group.label, group.exams.length])).toEqual([
      ['Fundamentals', 1],
      ['Associate', 2],
    ]);
  });

  it('puts exams without a known level under Other and retired exams only under Retired', () => {
    const groups = groupByLevel(
      [exam('A', ''), exam('B', 'Wizard'), exam('C', 'Expert', true), exam('D', 'Expert')],
      LEVELS,
    );
    expect(groups.map(group => [group.label, group.exams.map(item => item.code)])).toEqual([
      ['Expert', ['D']],
      ['Other', ['A', 'B']],
      ['Retired', ['C']],
    ]);
  });

  it('shows everything under Other when the provider has no levels', () => {
    expect(groupByLevel([exam('A', 'Associate')], []).map(group => group.label)).toEqual(['Other']);
  });
});

describe('initialOpenKeys', () => {
  const groups = [{ key: 'level:A' }, { key: 'other' }, { key: 'retired' }];
  it('opens every group except Retired by default', () =>
    expect(initialOpenKeys(groups, null, false)).toEqual(['level:A', 'other']));
  it('keeps what the person chose, even for Retired, and ignores groups that are gone', () => {
    expect(initialOpenKeys(groups, { other: false, retired: true, gone: true }, false)).toEqual(['level:A', 'retired']);
  });
  it('opens every group while searching', () =>
    expect(initialOpenKeys(groups, { other: false }, true)).toEqual(['level:A', 'other', 'retired']));
});

describe('withChoice', () => {
  it('adds a choice without losing the others', () => {
    expect(withChoice(null, 'retired', true)).toEqual({ retired: true });
    expect(withChoice({ other: false }, 'retired', true)).toEqual({ other: false, retired: true });
    expect(withChoice({ other: false }, 'other', true)).toEqual({ other: true });
  });
});
