import { describe, expect, it } from 'vitest';
import {
  answeredCount,
  answerQuestion,
  answerStates,
  backFromOverview,
  finishSession,
  goTo,
  openFromOverview,
  openOverview,
  restoreSession,
  startSession,
  unansweredCount,
} from './examFlow.js';

const ordinary = number => ({ number, type: 'multiple_choice', payload: { answers: ['A'] } });
const scenario = number => ({
  number,
  type: 'multiple_choice',
  panel: { kind: 'scenario' },
  payload: { answers: ['A'] },
});
const reveal = { number: 9, type: 'answer_reveal', payload: {} };

const begin = (questions, now = 0) => startSession({ questions, pass_percent: 70 }, 600, now);

describe('startSession', () => {
  it('starts running on the first question with a deadline', () => {
    expect(begin([ordinary(1)], 1000)).toMatchObject({
      phase: 'running',
      index: 0,
      deadline: 601000,
      limit: 600,
      passPercent: 70,
      locked: [],
    });
  });
});

describe('finishSession', () => {
  it('goes to the result and records the time used', () => {
    const finished = finishSession(begin([ordinary(1)]), 'submitted', 100_000);
    expect(finished).toMatchObject({ phase: 'result', finishedBy: 'submitted', usedSeconds: 100 });
  });

  it('goes to the self-check when there are reveal questions', () => {
    expect(finishSession(begin([ordinary(1), reveal]), 'time_up', 600_000).phase).toBe('selfcheck');
  });

  it('leaves a finished session alone', () => {
    const done = finishSession(begin([ordinary(1)]), 'submitted');
    expect(finishSession(done, 'time_up')).toBe(done);
  });
});

describe('moving through the exam', () => {
  it('locks a scenario question for good once it was left after the warning', () => {
    const session = { ...begin([scenario(1), scenario(2), ordinary(3)]), scenarioAcknowledged: true };
    const next = goTo(session, 1);
    expect(next.locked).toEqual([1]);
    expect(next.index).toBe(1);
  });

  it('does not move to an unreachable question', () => {
    const session = begin([ordinary(1), scenario(2), scenario(3)]);
    expect(goTo(session, 2)).toBe(session);
  });

  it('opens the overview and returns to a reachable question', () => {
    const overview = openOverview(begin([ordinary(1), ordinary(2)]));
    expect(overview.phase).toBe('overview');
    expect(openFromOverview(overview, 1)).toMatchObject({ phase: 'running', index: 1 });
    expect(backFromOverview(overview)).toMatchObject({ phase: 'running', index: 0 });
  });
});

describe('answers', () => {
  it('counts unanswered questions but not reveal questions', () => {
    const session = begin([ordinary(1), ordinary(2), reveal]);
    expect(unansweredCount(session)).toBe(2);
    expect(unansweredCount(answerQuestion(session, ordinary(1), ['A']))).toBe(1);
  });

  it('counts the answered questions and gives each question its state', () => {
    const session = answerQuestion(begin([ordinary(1), ordinary(2), reveal]), ordinary(1), ['A']);
    expect(answeredCount(session)).toBe(1);
    expect(answerStates(session)).toEqual(['answered', 'open', 'selfcheck']);
    expect(answerStates({ ...session, locked: [2] })[1]).toBe('locked');
  });
});

describe('restoreSession', () => {
  it('adds fields older sessions did not have and keeps null', () => {
    expect(restoreSession({ phase: 'running' })).toEqual({ locked: [], phase: 'running' });
    expect(restoreSession(null)).toBeNull();
  });
});
