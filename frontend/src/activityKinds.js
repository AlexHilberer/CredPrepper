export const ACTIVITY_KINDS = [
  { id: 'added', label: 'Questions added' },
  { id: 'verified', label: 'Verified' },
  { id: 'import', label: 'Imports' },
  { id: 'flagged', label: 'Flags' },
  { id: 'pdfs', label: 'PDF builds' },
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
