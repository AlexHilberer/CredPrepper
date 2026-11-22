import { boxAfter, outcomeOf } from './leitner.js';

/** What the API sends for a person and an exam: `{ enabled, boxes, marked, tags, stats, totals }`. */
export const EMPTY_STUDY = { enabled: true, boxes: {}, marked: [], tags: {}, stats: {}, totals: {} };

export const tagsOf = (study, number) =>
  Object.keys(study.tags)
    .filter(name => study.tags[name].includes(number))
    .sort((first, second) => first.localeCompare(second));

export const isMarked = (study, number) => study.marked.includes(number);

/** The record as the server will have it after `PUT study/tags/`, so the screen can change before the answer. */
export function withTags(study, number, tags, marked) {
  const spelled = tags.map(
    tag => Object.keys(study.tags).find(name => name.toLowerCase() === tag.toLowerCase()) ?? tag,
  );
  const next = {};
  for (const [name, numbers] of Object.entries(study.tags)) {
    const kept = numbers.filter(item => item !== number);
    if (kept.length > 0) next[name] = kept;
  }
  for (const name of spelled) next[name] = [...new Set([...(next[name] ?? []), number])].sort((a, b) => a - b);
  const others = study.marked.filter(item => item !== number);
  const nextMarked = marked === undefined ? study.marked : marked ? [...others, number].sort((a, b) => a - b) : others;
  return { ...study, tags: next, marked: nextMarked };
}

/** The record after one checked result (`previousBox` replaces the box of an earlier result being corrected). */
export function withResult(study, number, result, previousBox) {
  if (!study.enabled) return study;
  const start = previousBox ?? study.boxes[String(number)] ?? 0;
  return { ...study, boxes: { ...study.boxes, [String(number)]: boxAfter(start, outcomeOf(result)) } };
}

/** The tags used in the exam, for the tag picker. */
export const allTags = study => Object.keys(study.tags).sort((first, second) => first.localeCompare(second));
