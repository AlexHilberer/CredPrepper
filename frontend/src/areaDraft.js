/** Rows of the area editor: `id` is null for areas that do not exist yet; `key` identifies a row while editing. */
export function rowsFrom(areas) {
  return areas.map(area => ({ key: `a${area.id}`, id: area.id, name: area.name, count: area.count }));
}

export function addRow(rows, serial) {
  return [...rows, { key: `new${serial}`, id: null, name: '', count: 0 }];
}

export function moveRow(rows, index, step) {
  const target = index + step;
  if (target < 0 || target >= rows.length) return rows;
  const next = [...rows];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}

export const toBody = rows => ({ areas: rows.map(row => ({ ...(row.id === null ? {} : { id: row.id }), name: row.name.trim() })) });

export function isChanged(saved, rows) {
  const current = toBody(rows).areas;
  return current.length !== saved.length || current.some((area, index) => area.id !== saved[index].id || area.name !== saved[index].name);
}

/** The first problem with the names, or null. */
export function problemWith(rows) {
  const names = rows.map(row => row.name.trim().toLowerCase());
  if (rows.length === 0) return 'An exam needs at least one area.';
  if (names.some(name => !name)) return 'Every area needs a name.';
  if (new Set(names).size !== names.length) return 'Area names must be different.';
  return null;
}

/** Questions that would end up without an area after saving. */
export const questionsLeftWithoutArea = (saved, rows) => saved
  .filter(area => !rows.some(row => row.id === area.id))
  .reduce((total, area) => total + area.count, 0);
