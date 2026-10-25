const where = question => `question #${question.number} of ${question.exam_code}`;

export const areaNotice = question => `Question #${question.number} of ${question.exam_code} now has an area.`;

export function acceptNotice(question, problemId, isAccepted) {
  const label = question.problems.find(item => item.id === problemId)?.label.toLowerCase() ?? 'problem';
  return `${isAccepted ? 'Accepted' : 'Reopened'}: ${label} on ${where(question)}.`;
}
