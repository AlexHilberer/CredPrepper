const normalized = (key, value) => (key === 'level' ? (value ?? '') : value);

/**
 * The unsaved changes of all exams after `patch` is applied to one; values equal to the saved ones
 * are dropped (no level counts as '').
 */
export function mergeChange(pending, exam, patch) {
  const { [exam.slug]: previous = {}, ...rest } = pending;
  const merged = Object.fromEntries(
    Object.entries({ ...previous, ...patch }).filter(
      ([key, value]) => normalized(key, value) !== normalized(key, exam[key]),
    ),
  );
  return Object.keys(merged).length ? { ...rest, [exam.slug]: merged } : rest;
}
