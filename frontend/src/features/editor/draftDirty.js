/**
 * True when the draft differs from the one the editor started with. Switching the question type alone does not
 * count: every type keeps its own fields in the draft, so nothing is lost or added until one of them is filled in.
 */
export const isDirty = (initial, draft) =>
  JSON.stringify({ ...initial, type: '' }) !== JSON.stringify({ ...draft, type: '' });
