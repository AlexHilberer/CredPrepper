import { CONTEXT_LABELS } from '../../domain/question/questionTypes.js';

/** The filter groups an exam offers: areas and question kinds, each only when there is something to choose. */
export function filterGroups(exam) {
  const groups = [];
  if (exam.areas.length > 1) {
    groups.push({
      key: 'area',
      title: 'Areas',
      unit: 'areas',
      options: exam.areas.map(area => ({ value: String(area.id), label: area.name || 'No area', count: area.count })),
    });
  }
  const contexts = exam.contexts.filter(context => context.count > 0);
  if (contexts.length > 1) {
    groups.push({
      key: 'context',
      title: 'Question type',
      unit: 'types',
      options: contexts.map(context => ({
        value: context.kind,
        label: CONTEXT_LABELS[context.kind] ?? context.kind,
        count: context.count,
      })),
    });
  }
  return groups;
}

/** The selection without values the groups do not offer (a stale or hand-edited URL). */
export function knownSelection(groups, selected) {
  return Object.fromEntries(
    groups.map(group => {
      const offered = group.options.map(option => option.value);
      return [group.key, (selected[group.key] ?? []).filter(value => offered.includes(value))];
    }),
  );
}

export function summarize(groups, selected) {
  const known = knownSelection(groups, selected);
  const parts = groups
    .filter(group => known[group.key].length > 0)
    .map(group => {
      const values = known[group.key];
      return values.length === 1
        ? group.options.find(option => option.value === values[0]).label
        : `${values.length} ${group.unit}`;
    });
  return parts.length ? parts.join(' · ') : 'All questions';
}
