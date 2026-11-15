const LOCALE = 'en-GB';

export const formatNumber = value => value.toLocaleString(LOCALE);

const parse = isoText => {
  const date = new Date(isoText);
  return Number.isNaN(date.getTime()) ? null : date;
};

export function formatDate(isoText) {
  const date = isoText ? parse(isoText) : null;
  return date ? date.toLocaleDateString(LOCALE, { dateStyle: 'medium' }) : '';
}

export function formatDateTime(isoText) {
  const date = isoText ? parse(isoText) : null;
  return date ? date.toLocaleString(LOCALE, { dateStyle: 'medium', timeStyle: 'short' }) : '';
}

/** A calendar day such as `2026-03-02` as "2 Mar". */
export function formatShortDay(isoDay) {
  const date = parse(`${isoDay}T00:00:00`);
  return date ? date.toLocaleDateString(LOCALE, { day: 'numeric', month: 'short' }) : '';
}

/** "1 question" or "3 questions"; `verbs` ([singular, plural], such as ['is', 'are']) are appended to the count. */
export function pluralize(count, noun, verbs) {
  const text = `${count} ${noun}${count === 1 ? '' : 's'}`;
  return verbs ? `${text} ${verbs[count === 1 ? 0 : 1]}` : text;
}
