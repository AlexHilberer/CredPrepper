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
