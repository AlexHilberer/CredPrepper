/**
 * Shows the result of an action at once (`apply`), saves it, and undoes it (`revert`) when saving
 * fails; the error still reaches the caller.
 */
export async function optimistically({ apply, revert, save }) {
  apply();
  try {
    return await save();
  } catch (error) {
    revert();
    throw error;
  }
}

export const withId = (ids, id) => new Set(ids).add(id);

export function withoutId(ids, id) {
  const next = new Set(ids);
  next.delete(id);
  return next;
}
