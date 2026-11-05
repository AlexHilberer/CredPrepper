export function moveItem(response, { item, fromSlotId }, toSlotId, isReusable) {
  const next = { ...response };
  if (fromSlotId) delete next[fromSlotId];
  if (!toSlotId) return next;
  const displaced = next[toSlotId];
  if (!isReusable && !fromSlotId) {
    for (const slotId of Object.keys(next)) if (next[slotId] === item) delete next[slotId];
  }
  next[toSlotId] = item;
  if (fromSlotId && displaced) next[fromSlotId] = displaced;
  return next;
}

const sameSelection = (first, second) =>
  first && second && first.item === second.item && (first.fromSlotId ?? null) === (second.fromSlotId ?? null);

/**
 * Tap-to-place for screens without dragging: the first tap picks an item up, the next tap on a target puts it down.
 * `tap` is `{ kind: 'item', item, fromSlotId? }`, `{ kind: 'slot', slotId }` or `{ kind: 'pool' }`;
 * returns the new response and selection.
 */
export function tapAction(response, selection, tap, isReusable) {
  const place = slotId => ({ response: moveItem(response, selection, slotId, isReusable), selection: null });
  if (tap.kind === 'pool') return selection?.fromSlotId ? place(null) : { response, selection: null };
  if (tap.kind === 'slot') {
    if (selection) return selection.fromSlotId === tap.slotId ? { response, selection: null } : place(tap.slotId);
    const item = response[tap.slotId];
    return item ? { response, selection: { item, fromSlotId: tap.slotId } } : { response, selection };
  }
  const picked = { item: tap.item, fromSlotId: tap.fromSlotId ?? null };
  if (sameSelection(selection, picked)) return { response, selection: null };
  if (selection && picked.fromSlotId) return place(picked.fromSlotId);
  return { response, selection: picked };
}

const STEP_LABEL = /^(step\s*)?\d+[:.]?$/i;

/**
 * Whether every target is named like a position ("Step 1", "2"): the editor's cue for an ordering
 * question, before items and answers are set.
 */
export const hasStepLabels = slots =>
  slots.length > 0 && slots.every(slot => STEP_LABEL.test((slot.label ?? '').trim()));

/** A drag and drop whose targets are positions ("Step 1", "2", ...): each item used at most once, no template. */
export function isOrdering(payload) {
  const { slots = [], template = '', reuse = false } = payload ?? {};
  const answers = slots.map(slot => slot.answer);
  return (
    slots.length > 0 &&
    !template.trim() &&
    !reuse &&
    slots.every(slot => STEP_LABEL.test((slot.label ?? '').trim())) &&
    new Set(answers).size === answers.length
  );
}
