import { describe, expect, it } from 'vitest';
import { emptyResponse, expectedAnswers, gradeQuestion, isAnswered } from './grading.js';

const multipleChoice = answers => ({ type: 'multiple_choice', payload: { answers } });

describe('gradeQuestion', () => {
  it('requires the exact set of answers for multiple choice', () => {
    expect(gradeQuestion(multipleChoice(['A', 'C']), ['C', 'A'])).toEqual({ correct: 1, total: 1 });
    expect(gradeQuestion(multipleChoice(['A', 'C']), ['A'])).toEqual({ correct: 0, total: 1 });
    expect(gradeQuestion(multipleChoice(['A']), ['A', 'B'])).toEqual({ correct: 0, total: 1 });
  });

  it('counts correct dropdown blanks', () => {
    const question = {
      type: 'dropdown',
      payload: {
        blanks: [
          { id: 'one', answer: 'x' },
          { id: 'two', answer: 'y' },
        ],
      },
    };
    expect(gradeQuestion(question, { one: 'x', two: 'z' })).toEqual({ correct: 1, total: 2 });
  });

  it('counts correct drag and drop slots', () => {
    const question = {
      type: 'drag_drop',
      payload: {
        slots: [
          { id: 'a', answer: 'Standard' },
          { id: 'b', answer: 'Intra-class' },
        ],
      },
    };
    expect(gradeQuestion(question, { a: 'Standard', b: 'Intra-class' })).toEqual({ correct: 2, total: 2 });
  });

  it('counts correct statements by index', () => {
    const question = { type: 'statements', payload: { statements: [{ answer: 'Yes' }, { answer: 'No' }] } };
    expect(gradeQuestion(question, { 0: 'Yes', 1: 'Yes' })).toEqual({ correct: 1, total: 2 });
  });

  it('does not grade answer reveal questions', () => {
    expect(gradeQuestion({ type: 'answer_reveal', payload: {} }, {})).toBeNull();
  });
});

describe('isAnswered', () => {
  it('is false for an empty response and true once something is picked', () => {
    const question = multipleChoice(['A']);
    expect(isAnswered(question, emptyResponse(question))).toBe(false);
    expect(isAnswered(question, ['A'])).toBe(true);
    expect(isAnswered({ type: 'dropdown' }, { one: '' })).toBe(false);
    expect(isAnswered({ type: 'dropdown' }, { one: 'x' })).toBe(true);
  });
});

describe('expectedAnswers', () => {
  it('lists the key and answer of every blank, slot and statement', () => {
    expect(expectedAnswers({ type: 'dropdown', payload: { blanks: [{ id: 'b1', answer: 'x' }] } })).toEqual([
      ['b1', 'x'],
    ]);
    expect(expectedAnswers({ type: 'drag_drop', payload: { slots: [{ id: 's1', answer: 'y' }] } })).toEqual([
      ['s1', 'y'],
    ]);
    expect(
      expectedAnswers({ type: 'statements', payload: { statements: [{ answer: 'Yes' }, { answer: 'No' }] } }),
    ).toEqual([
      [0, 'Yes'],
      [1, 'No'],
    ]);
  });

  it('has none for choices and reveal questions', () => {
    expect(expectedAnswers(multipleChoice(['A']))).toEqual([]);
    expect(expectedAnswers({ type: 'answer_reveal', payload: {} })).toEqual([]);
  });
});
