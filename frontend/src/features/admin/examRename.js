/** The fields of a rename that differ from the saved exam (trimmed); null when nothing changes or a field is empty. */
export function renameChanges(exam, { code, title }) {
  const next = { code: code.trim(), title: title.trim() };
  if (!next.code || !next.title) return null;
  const changes = Object.fromEntries(Object.entries(next).filter(([key, value]) => value !== exam[key]));
  return Object.keys(changes).length ? changes : null;
}
