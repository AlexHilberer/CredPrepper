export const VERDICT_LABELS = {
  ok: 'Still correct',
  outdated: 'Outdated',
  answer_differs: 'Answer differs',
  ambiguous: 'Ambiguous',
  inconclusive: 'Inconclusive',
  failed: 'Check failed',
};

const TONES = {
  ok: 'chip-success',
  outdated: 'chip-warning',
  answer_differs: 'chip-danger',
  ambiguous: 'chip-warning',
};
const SEVERITY = ['answer_differs', 'outdated', 'ambiguous'];

export const EXAM_POLL_MS = 10_000;
export const QUESTION_POLL_MS = 5000;
export const MAX_IDLE_POLLS = 6;
export const MAX_QUESTION_POLLS = 24;

export const verdictLabel = verdict => VERDICT_LABELS[verdict] ?? verdict;

export const verdictChipClass = verdict => `chip ${TONES[verdict] ?? ''}`.trim();

/** The verdicts with a count, in the order of VERDICT_LABELS, as [verdict, count] pairs. */
export const summaryRows = summary =>
  Object.keys(VERDICT_LABELS)
    .filter(verdict => summary?.[verdict] > 0)
    .map(verdict => [verdict, summary[verdict]]);

/** Worst verdict first, then by question number. */
export function sortFindings(findings) {
  const rank = verdict => SEVERITY.indexOf(verdict) + 1 || SEVERITY.length + 1;
  return [...findings].sort((a, b) => rank(a.verdict) - rank(b.verdict) || a.number - b.number);
}

/** A short plain-text preview of question text: pictures and tags become short markers. */
export function excerpt(text, length = 160) {
  const plain = String(text ?? '')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '[picture]')
    .replace(/<[^>]+>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  return plain.length > length ? `${plain.slice(0, length).trimEnd()}…` : plain;
}

/** Model-supplied links are opened only when they are plain web addresses. */
export function safeUrl(url) {
  try {
    return ['http:', 'https:'].includes(new URL(url).protocol) ? url : null;
  } catch {
    return null;
  }
}

export const startRun = (queued, since) => ({ queued, since, key: 0, idle: 0, status: 'running' });

/** The run after one more answer: done when every queued question has a new check, stalled after too many unchanged answers. */
export function nextRun(run, data, maxIdle = MAX_IDLE_POLLS) {
  const key = data.checked_since;
  const idle = key === run.key ? run.idle + 1 : 0;
  const isDone = key >= run.queued;
  return { ...run, key, idle, status: isDone ? 'done' : idle >= maxIdle ? 'stalled' : 'running' };
}

/** True when `after` is a check made later than `before` (either may be null). */
export const isNewCheck = (before, after) => Boolean(after) && after.checked_at !== (before?.checked_at ?? null);
