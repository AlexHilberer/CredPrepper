import { MEMORY_GROUPS, boxAfter, memoryGroupOf, memoryOf, outcomeOf, percentOf } from '../../domain/study/leitner.js';

export const EMPTY_COUNTS = { seen: 0, good: 0, partial: 0, wrong: 0 };

const OUTCOME_TEXT = { good: 'Good', partial: 'Partly right', wrong: 'Wrong' };

/** The two ratings of a card that cannot be graded (the solution is only shown). */
export const SELF_RATINGS = [
  { label: 'I was right', result: { correct: 1, total: 1 } },
  { label: 'I was wrong', result: { correct: 0, total: 1 } },
];

export const countResult = (counts, outcome) => ({ ...counts, seen: counts.seen + 1, [outcome]: counts[outcome] + 1 });

/** A corrected result replaces the earlier one without counting another card. */
export const recountResult = (counts, from, to) =>
  from === to ? counts : { ...counts, [from]: counts[from] - 1, [to]: counts[to] + 1 };

/** What a card's result becomes in the session: the box before it, the outcome and the box after it. */
export function resultOf(boxes, number, result) {
  const previousBox = memoryOf(boxes, number);
  const outcome = outcomeOf(result);
  return { number, previousBox, outcome, box: boxAfter(previousBox, outcome) };
}

/** The same card re-reported as `outcome`, keeping the box it had before the first report. */
export const correctedResult = (reported, outcome) => ({
  ...reported,
  outcome,
  box: boxAfter(reported.previousBox, outcome),
});

export const outcomeText = outcome => OUTCOME_TEXT[outcome];

export function resultLine({ outcome, box }, isRemembered = true) {
  return isRemembered ? `${OUTCOME_TEXT[outcome]} · box ${box} of 5` : OUTCOME_TEXT[outcome];
}

/** The corrections offered for an outcome; `result` is what is reported again (with `replace`). */
export function adjustments(outcome) {
  const knew = { label: 'I actually knew it', outcome: 'good', result: { correct: 1, total: 1 } };
  const didNot = { label: 'I did not really know it', outcome: 'wrong', result: { correct: 0, total: 1 } };
  if (outcome === 'wrong') return [knew];
  return outcome === 'good' ? [didNot] : [knew, didNot];
}

/** How many of the pool's questions are New, Poor, Medium and Good. */
export function poolDistribution(numbers, boxes) {
  const counts = Object.fromEntries(MEMORY_GROUPS.map(group => [group.value, 0]));
  for (const number of numbers) counts[memoryGroupOf(memoryOf(boxes, number))] += 1;
  return MEMORY_GROUPS.map(group => ({
    value: group.value,
    label: group.label,
    count: counts[group.value],
    percent: percentOf(counts[group.value], numbers.length),
  }));
}
