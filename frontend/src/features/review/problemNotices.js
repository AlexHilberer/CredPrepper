const where = question => `question #${question.number} of ${question.exam_code}`;

export const areaNotice = question => `Question #${question.number} of ${question.exam_code} now has an area.`;

export function acceptNotice(question, problemId, isAccepted) {
  const label = question.problems.find(item => item.id === problemId)?.label.toLowerCase() ?? 'problem';
  return `${isAccepted ? 'Accepted' : 'Reopened'}: ${label} on ${where(question)}.`;
}

/**
 * Whether resolving `problemId` takes the question out of the list of open problems: no other open
 * problem is left on it.
 */
export const leavesOpenList = (question, problemId) =>
  question.problems.every(problem => problem.accepted || problem.id === problemId);
