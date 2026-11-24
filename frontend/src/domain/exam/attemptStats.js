/** The mean of the percentages of all recorded exams, rounded, or null when there are none. */
export function averagePercent(attempts) {
  if (!attempts?.length) return null;
  return Math.round(attempts.reduce((sum, attempt) => sum + attempt.percent, 0) / attempts.length);
}
