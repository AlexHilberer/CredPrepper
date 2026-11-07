import {
  isScenario,
  lockAfterLeaving,
  needsSelfCheck,
  reachableIndexes,
  remainingSeconds,
} from '../../domain/exam/examMode.js';
import { emptyResponse, isAnswered } from '../../domain/question/grading.js';

const isPlaying = session => session.phase === 'running' || session.phase === 'overview';

/** A scenario question only counts as seen once its warning was confirmed. */
export const isShown = session => !isScenario(session.questions[session.index]) || session.scenarioAcknowledged;

export function startSession(response, limitSeconds, now = Date.now()) {
  return {
    phase: 'running',
    questions: response.questions,
    responses: {},
    selfGrades: {},
    locked: [],
    scenarioAcknowledged: false,
    index: 0,
    deadline: now + limitSeconds * 1000,
    limit: limitSeconds,
    passPercent: response.pass_percent,
  };
}

/** A session read back from storage, with fields older versions did not store. */
export const restoreSession = saved => (saved ? { locked: [], ...saved } : null);

export function finishSession(session, reason, now = Date.now()) {
  if (!isPlaying(session)) return session;
  return {
    ...session,
    locked: lockAfterLeaving(session.locked, session.questions[session.index], isShown(session)),
    phase: needsSelfCheck(session.questions) ? 'selfcheck' : 'result',
    finishedBy: reason,
    usedSeconds: session.limit - remainingSeconds(session.deadline, now),
  };
}

export function goTo(session, target) {
  if (
    target === session.index ||
    !reachableIndexes(session.questions, session.locked, session.index, isShown(session)).has(target)
  )
    return session;
  return {
    ...session,
    locked: lockAfterLeaving(session.locked, session.questions[session.index], isShown(session)),
    index: target,
  };
}

export const openOverview = session => ({
  ...session,
  locked: lockAfterLeaving(session.locked, session.questions[session.index], isShown(session)),
  phase: 'overview',
});

export function openFromOverview(session, index) {
  return reachableIndexes(session.questions, session.locked, session.index).has(index)
    ? { ...session, phase: 'running', index }
    : session;
}

export function backFromOverview(session) {
  const reachable = [...reachableIndexes(session.questions, session.locked, session.index, true)];
  return reachable.length
    ? { ...session, phase: 'running', index: reachable.includes(session.index) ? session.index : reachable[0] }
    : session;
}

export const answerQuestion = (session, question, response) => ({
  ...session,
  responses: { ...session.responses, [question.number]: response },
});

export const responseOf = (session, question) => session.responses[question.number] ?? emptyResponse(question);

/** Questions that need an answer and have none (reveal questions are graded afterwards by the user). */
export const unansweredCount = session =>
  session.questions.filter(
    question => question.type !== 'answer_reveal' && !isAnswered(question, responseOf(session, question)),
  ).length;
