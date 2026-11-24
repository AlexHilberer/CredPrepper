/** The runner link that continues at the first unanswered question. */
export function continueUrl(questionsUrl, { resume_page, resume_number }) {
  const focus = resume_number == null ? '' : `&focus=${resume_number}`;
  return `${questionsUrl}?page=${resume_page}${focus}`;
}
