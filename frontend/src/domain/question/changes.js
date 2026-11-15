const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/** What differs between two versions of a question, as labels for a reader (empty when they are alike). */
export function changedFields(before, after) {
  const changed = [];
  if (before.stem !== after.stem) changed.push('Question text');
  if (!same(before.payload?.answers, after.payload?.answers)) changed.push('Correct answer');
  if (!same({ ...before.payload, answers: null }, { ...after.payload, answers: null })) changed.push('Options');
  if (before.answer_text !== after.answer_text) changed.push('Answer text');
  if (before.explanation !== after.explanation) changed.push('Explanation');
  return changed;
}

/** The earlier version stored on a question, shaped like a question so a card can show it. */
export const previousVersion = question => ({
  ...question,
  ...question.previous,
  previous: undefined,
  status: question.previous.status,
  can_edit: false,
  can_delete: false,
  can_verify: false,
});
