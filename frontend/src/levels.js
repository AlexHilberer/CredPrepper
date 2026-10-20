export const OTHER_GROUP = 'Other';
export const RETIRED_GROUP = 'Retired';

/** Groups a provider's exams by level in the provider's order, then Other (no or unknown level), then Retired; empty groups are left out. */
export function groupByLevel(exams, levels = []) {
  const active = exams.filter(exam => !exam.is_retired);
  const groups = levels.map(level => ({ key: `level:${level}`, label: level, exams: active.filter(exam => exam.level === level) }));
  groups.push({ key: 'other', label: OTHER_GROUP, exams: active.filter(exam => !levels.includes(exam.level)) });
  groups.push({ key: 'retired', label: RETIRED_GROUP, exams: exams.filter(exam => exam.is_retired) });
  return groups.filter(group => group.exams.length > 0);
}

/** The groups that start open: all while searching, otherwise the remembered ones, otherwise the first. */
export function initialOpenKeys(groups, remembered, isSearching) {
  if (isSearching) return groups.map(group => group.key);
  const known = (remembered ?? []).filter(key => groups.some(group => group.key === key));
  return known.length || remembered ? known : groups.slice(0, 1).map(group => group.key);
}
