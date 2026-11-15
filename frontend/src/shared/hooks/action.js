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
    const error = new Error(errorMessage(failure), { cause: failure });
    if (failure?.fields) error.fields = failure.fields;
    return { ok: false, error };
  }
}

/** The per-field messages of a failure, or `{ form: message }` when it is not about a field ({} without one). */
export const fieldsOf = error => (error ? (error.fields ?? { form: errorMessage(error) }) : {});
