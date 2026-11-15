/** The runner link that continues at the first unanswered question. */
export function continueUrl(questionsUrl, { resume_page, resume_number }) {
  const focus = resume_number == null ? '' : `&focus=${resume_number}`;
  return `${questionsUrl}?page=${resume_page}${focus}`;
}

/** Shares of an exam answered and answered correctly, for the progress panel. */
export function describeProgress({ total, answered, correct }) {
  const percent = (part, whole) => (whole ? Math.round((part / whole) * 100) : 0);
  return { percentDone: percent(answered, total), percentCorrect: percent(correct, answered) };
}
