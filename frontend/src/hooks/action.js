/** The readable text of anything that was thrown. */
export function errorMessage(failure) {
  const text = failure instanceof Error ? failure.message : String(failure ?? '');
  return text.trim() || 'Something went wrong. Try again.';
}

/** Runs `task` and reports instead of throwing. */
export async function attempt(task) {
  try {
    return { ok: true, value: await task() };
  } catch (failure) {
    return { ok: false, error: new Error(errorMessage(failure), { cause: failure }) };
  }
}
