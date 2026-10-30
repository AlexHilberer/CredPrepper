/** True when the draft differs from the one the editor started with. */
export const isDirty = (initial, draft) => JSON.stringify(initial) !== JSON.stringify(draft);
