/** Shares of an exam answered and answered correctly, for the progress panel. */
export function describeProgress({ total, answered, correct }) {
  const percent = (part, whole) => (whole ? Math.round((part / whole) * 100) : 0);
  return { percentDone: percent(answered, total), percentCorrect: percent(correct, answered) };
}
