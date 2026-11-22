import { useEffect, useState } from 'react';
import { api } from '../../shared/lib/api.js';
import { useAuth } from '../../shared/session/auth.jsx';
import {
  answerQuestion,
  backFromOverview,
  finishSession,
  goTo,
  openFromOverview,
  openOverview,
  restoreSession,
  startSession,
} from './examFlow.js';
import { clearSession, loadSession, saveSession } from '../../domain/exam/examSession.js';
import { questionResults, remainingSeconds, scoreExam } from '../../domain/exam/examMode.js';
import useAction from '../../shared/hooks/useAction.js';

/**
 * The exam in progress: state kept in `localStorage`, a deadline-based timer, and saving the
 * attempt once it is over.
 */
export default function useExamSession(examSlug) {
  const { user } = useAuth();
  const [session, setSession] = useState(() => restoreSession(loadSession(user.id, examSlug)));
  const [now, setNow] = useState(Date.now());
  const [isAttemptSaved, setIsAttemptSaved] = useState(false);
  const phase = session?.phase;
  const isTracking = user.preferences.track_progress;
  const isAttemptPending = phase === 'result' && isTracking && !isAttemptSaved;

  const saveAttempt = useAction(async () => {
    const score = scoreExam(session.questions, session.responses, session.selfGrades);
    await api.saveAttempt(examSlug, {
      points: score.points,
      max_points: score.max,
      questions: session.questions.length,
      time_limit: session.limit,
      time_used: session.usedSeconds,
      finished_by: session.finishedBy,
      results: questionResults(session.questions, session.responses, session.selfGrades),
    });
    setIsAttemptSaved(true);
  });

  // The stored session stays until the attempt is saved, so a failed save can be retried after a reload.
  useEffect(() => {
    if (session && (phase !== 'result' || isAttemptPending)) saveSession(user.id, examSlug, session);
    else clearSession(user.id, examSlug);
  }, [session, isAttemptPending]);

  useEffect(() => {
    if (phase === 'result' && isTracking) saveAttempt.run();
  }, [phase]);

  useEffect(() => {
    if (phase !== 'running' && phase !== 'overview') return undefined;
    function tick() {
      setNow(Date.now());
      if (remainingSeconds(session.deadline) === 0) setSession(current => finishSession(current, 'time_up'));
    }
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [phase]);

  const change =
    transition =>
    (...args) =>
      setSession(current => transition(current, ...args));

  return {
    session,
    phase,
    now,
    attempt: {
      isPending: isAttemptPending,
      isSaving: saveAttempt.isBusy,
      error: saveAttempt.error,
      retry: saveAttempt.run,
    },
    start: (response, limitSeconds) => {
      setIsAttemptSaved(false);
      setSession(startSession(response, limitSeconds));
    },
    discard: () => setSession(null),
    update: patch => setSession(current => ({ ...current, ...patch })),
    answer: change(answerQuestion),
    finish: change(finishSession),
    goTo: change(goTo),
    openOverview: change(openOverview),
    openFromOverview: change(openFromOverview),
    backFromOverview: change(backFromOverview),
  };
}
