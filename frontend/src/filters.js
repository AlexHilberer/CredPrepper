export function isSelected(selected, value) {
  return selected.length === 0 || selected.includes(value);
}

export function toggleOption(selected, value, allValues) {
  const current = selected.length === 0 ? allValues : selected;
  const next = current.includes(value) ? current.filter(item => item !== value) : [...current, value];
  if (next.length === 0) return selected;
  return next.length === allValues.length ? [] : allValues.filter(item => next.includes(item));
}
