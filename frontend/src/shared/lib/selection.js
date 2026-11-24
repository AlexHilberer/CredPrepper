import { matchesSearch } from './search.js';

export const MIN_SEARCHABLE = 8;
const MAX_NAMED = 3;
const compact = text => text.toLowerCase().replace(/[^a-z0-9]+/g, '');

/** The options whose label or keywords match the query, those whose label starts with it first. */
export function filterOptions(options, query) {
  if (!query.trim()) return options;
  const start = compact(query);
  const isPrefix = option => start !== '' && compact(option.label).startsWith(start);
  return options
    .filter(option => matchesSearch(query, `${option.label} ${option.keywords ?? ''}`))
    .sort((a, b) => Number(isPrefix(b)) - Number(isPrefix(a)));
}

/** `[{ group, options }]` in order of first appearance; options without a group share the group `''`. */
export function groupOptions(options) {
  const groups = new Map();
  for (const option of options) {
    const name = option.group ?? '';
    groups.set(name, [...(groups.get(name) ?? []), option]);
  }
  return [...groups].map(([group, members]) => ({ group, options: members }));
}

export function isChecked(selected, value, emptyMeansAll = true) {
  return (emptyMeansAll && selected.length === 0) || selected.includes(value);
}

/** Toggles one value; with `emptyMeansAll` an empty list is "all" and the last item cannot be unchecked. */
export function toggleValue(selected, value, allValues, emptyMeansAll = true) {
  const current = emptyMeansAll && selected.length === 0 ? allValues : selected;
  const next = current.includes(value) ? current.filter(item => item !== value) : [...current, value];
  if (!emptyMeansAll)
    return [...allValues.filter(item => next.includes(item)), ...next.filter(item => !allValues.includes(item))];
  if (next.length === 0) return selected;
  return next.length === allValues.length ? [] : allValues.filter(item => next.includes(item));
}

export function selectAll(allValues, emptyMeansAll = true) {
  return emptyMeansAll ? [] : [...allValues];
}

/** Whether the "Select all" control has something to do. */
export function canSelectAll(selected, allValues, emptyMeansAll = true) {
  return emptyMeansAll ? selected.length > 0 : selected.length < allValues.length;
}

/** The trigger text: the chosen labels, "+N more" past three, a count with `summaryUnit`, or the "all"/empty text. */
export function summarize({ options, value, multiple, allLabel, emptyMeansAll = true, summaryUnit, placeholder }) {
  const labelOf = item => options.find(option => option.value === item)?.label ?? item;
  if (!multiple) return value ? labelOf(value) : (allLabel ?? placeholder ?? 'Choose…');
  if (value.length === 0) {
    if (!emptyMeansAll) return placeholder ?? 'None selected';
    return allLabel ?? (summaryUnit ? `All ${summaryUnit}` : 'All');
  }
  if (value.length === 1) return labelOf(value[0]);
  if (summaryUnit) return `${value.length} ${summaryUnit}`;
  const labels = value.map(labelOf);
  return labels.length <= MAX_NAMED ? labels.join(', ') : `${labels.slice(0, 2).join(', ')} +${labels.length - 2} more`;
}

/**
 * The row to highlight after a key in the list: arrows move one row, Home and End jump. `-1` is the search field
 * (when there is one), so the arrow up from the first row goes back to typing.
 */
export function moveActive(current, key, count, hasSearch = true) {
  if (count === 0) return -1;
  if (key === 'ArrowDown') return Math.min(current + 1, count - 1);
  if (key === 'ArrowUp') return Math.max(current - 1, hasSearch ? -1 : 0);
  if (key === 'Home') return 0;
  if (key === 'End') return count - 1;
  return current;
}
