import { describe, expect, it } from 'vitest';
import { defaultMinutes, formatClock, groupLabel, isPassed, maxPoints, needsSelfCheck, remainingSeconds, scoreExam, scoreQuestion, weightsBody } from './examMode.js';

const dragDrop = { number: 1, type: 'drag_drop', area: 'Compute', payload: { slots: [{ id: 'a', answer: 'x' }, { id: 'b', answer: 'y' }, { id: 'c', answer: 'z' }] } };
const choice = { number: 2, type: 'multiple_choice', area: 'Compute', payload: { answers: ['A', 'C'] } };
const statements = { number: 3, type: 'statements', area: 'Network', payload: { statements: [{ answer: true }, { answer: false }] } };
const reveal = { number: 4, type: 'answer_reveal', area: 'Network', payload: {} };
const caseQuestion = { number: 5, type: 'multiple_choice', area: 'Compute', panel: { kind: 'case_study' }, payload: { answers: ['B'] } };

describe('scoring', () => {
  it('counts every solution as a point', () => {
    expect(maxPoints(dragDrop)).toBe(3);
    expect(maxPoints(choice)).toBe(2);
    expect(maxPoints(statements)).toBe(2);
    expect(maxPoints(reveal)).toBe(1);
  });

  it('gives a drag and drop with three targets up to three points', () => {
    expect(scoreQuestion(dragDrop, { a: 'x', b: 'y', c: 'z' })).toEqual({ points: 3, max: 3 });
    expect(scoreQuestion(dragDrop, { a: 'x', b: 'wrong' })).toEqual({ points: 1, max: 3 });
  });

  it('rewards correct ticks and subtracts wrong ones without going below zero', () => {
    expect(scoreQuestion(choice, ['A', 'C'])).toEqual({ points: 2, max: 2 });
    expect(scoreQuestion(choice, ['A'])).toEqual({ points: 1, max: 2 });
    expect(scoreQuestion(choice, ['A', 'B'])).toEqual({ points: 0, max: 2 });
    expect(scoreQuestion(choice, ['B', 'D'])).toEqual({ points: 0, max: 2 });
    expect(scoreQuestion(choice, [])).toEqual({ points: 0, max: 2 });
  });

  it('scores a reveal question by the user\'s own verdict', () => {
    expect(scoreQuestion(reveal, {}, true)).toEqual({ points: 1, max: 1 });
    expect(scoreQuestion(reveal, {}, false)).toEqual({ points: 0, max: 1 });
  });
});

describe('scoreExam', () => {
  const questions = [dragDrop, choice, statements, reveal, caseQuestion];
  const responses = { 1: { a: 'x', b: 'y', c: 'z' }, 2: ['A'], 5: ['B'] };

  it('totals the points and groups them by area, with case study and scenario as groups of their own', () => {
    const result = scoreExam(questions, responses, { 4: true });
    expect(result).toMatchObject({ points: 6, max: 9, percent: 67 });
    expect(result.groups.map(group => [group.label, group.points, group.max])).toEqual([['Compute', 4, 5], ['Network', 1, 3], ['Case study', 1, 1]]);
  });

  it('counts blank questions as zero', () => {
    expect(scoreExam(questions, {}, {}).points).toBe(0);
  });

  it('names the group of a question', () => {
    expect(groupLabel(caseQuestion)).toBe('Case study');
    expect(groupLabel({ panel: { kind: 'scenario' }, area: 'X' })).toBe('Scenario');
    expect(groupLabel({ area: null })).toBe('No area');
  });
});

describe('the pass mark', () => {
  it('needs the share of the total only', () => {
    expect(isPassed(7, 10, 70)).toBe(true);
    expect(isPassed(69, 100, 70)).toBe(false);
    expect(isPassed(0, 0, 70)).toBe(false);
  });
});

describe('time', () => {
  it('allows a minute and a half per question by default', () => {
    expect(defaultMinutes(60)).toBe(90);
    expect(defaultMinutes(1)).toBe(2);
  });

  it('counts down to zero and never below', () => {
    expect(remainingSeconds(10_500, 10_000)).toBe(1);
    expect(remainingSeconds(10_000, 20_000)).toBe(0);
  });

  it('formats the clock', () => {
    expect(formatClock(65)).toBe('01:05');
    expect(formatClock(5400)).toBe('1:30:00');
  });
});

describe('setup helpers', () => {
  it('turns typed weights into the wish, ignoring blanks and nonsense', () => {
    expect(weightsBody({ 1: '3', 2: '', 3: 'abc', none: '1' })).toEqual({ 1: 3, none: 1 });
    expect(weightsBody({ 1: '', 2: '0' })).toBeUndefined();
  });

  it('asks for a self check only when reveal questions are in the exam', () => {
    expect(needsSelfCheck([choice, reveal])).toBe(true);
    expect(needsSelfCheck([choice])).toBe(false);
  });
});
