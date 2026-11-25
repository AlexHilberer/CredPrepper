export const ACTIVITY_KINDS = [
  { id: 'added', label: 'Questions added', icon: 'plus' },
  { id: 'verified', label: 'Verified', icon: 'verify' },
  { id: 'import', label: 'Imports', icon: 'upload' },
  { id: 'flagged', label: 'Flags', icon: 'flag' },
  { id: 'pdfs', label: 'PDF builds', icon: 'download' },
];

/** What the log shows at first: everything but the PDF builds, which are many (the weekly rebuild). */
export const DEFAULT_ACTIVITY_KINDS = ['added', 'verified', 'import', 'flagged'];

/** `kinds` with `id` switched on or off; at least one kind always stays on. */
export function toggleKind(kinds, id) {
  if (!kinds.includes(id))
    return ACTIVITY_KINDS.map(kind => kind.id).filter(item => item === id || kinds.includes(item));
  return kinds.length > 1 ? kinds.filter(item => item !== id) : kinds;
}

export const PAGE = 40;

/** The entries (newest first) as `[{ day, entries }]`, one group per calendar day of `dayOf(entry)`. */
export function groupByDay(entries, dayOf) {
  const groups = [];
  for (const entry of entries) {
    const day = dayOf(entry.when);
    const last = groups[groups.length - 1];
    if (last?.day === day) last.entries.push(entry);
    else groups.push({ day, entries: [entry] });
  }
  return groups;
}
