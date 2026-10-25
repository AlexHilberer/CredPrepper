const OTHER_GROUP = 'Other';
const RETIRED_GROUP = 'Retired';

/** Groups a provider's exams by level in the provider's order, then Other (no or unknown level), then Retired; empty groups are left out. */
export function groupByLevel(exams, levels = []) {
  const active = exams.filter(exam => !exam.is_retired);
  const groups = levels.map(level => ({ key: `level:${level}`, label: level, exams: active.filter(exam => exam.level === level) }));
  groups.push({ key: 'other', label: OTHER_GROUP, exams: active.filter(exam => !levels.includes(exam.level)) });
  groups.push({ key: 'retired', label: RETIRED_GROUP, exams: exams.filter(exam => exam.is_retired) });
  return groups.filter(group => group.exams.length > 0);
}

/** The group keys the user has closed, given the keys that are open. */
export const closedKeysOf = (groups, openKeys) => groups.map(group => group.key).filter(key => !openKeys.includes(key));

/** Every group starts open; only groups the user closed earlier stay closed, and all open while searching. */
export function initialOpenKeys(groups, closedKeys, isSearching) {
  const closed = isSearching ? [] : (closedKeys ?? []);
  return groups.map(group => group.key).filter(key => !closed.includes(key));
}
