import { describe, expect, it } from 'vitest';
import { TYPE_LABELS } from './questionTypes.js';
import { validateDraft } from './draftValidate.js';
import { exampleDraft, exampleQuestion } from './typeExamples.js';

const QUESTION_TYPES = Object.keys(TYPE_LABELS);

describe('exampleQuestion', () => {
  it('has a complete, answerable example for every question type', () => {
    for (const type of QUESTION_TYPES) {
      const question = exampleQuestion(type);
      expect(question.type).toBe(type);
      expect(question.stem.length).toBeGreaterThan(10);
      if (type === 'multiple_choice') expect(question.payload.answers).toEqual(['A']);
      if (type === 'dropdown') expect(question.payload.blanks.map(blank => blank.answer)).toEqual(['sorted', 'print']);
      if (type === 'drag_drop') expect(question.payload.slots.map(slot => slot.answer)).toEqual(['Compute', 'Storage', 'Networking']);
      if (type === 'statements') expect(question.payload.statements.map(item => item.answer)).toEqual(['Yes', 'No']);
      if (type === 'answer_reveal') expect(question.answer_text).toMatch(/portal/);
    }
  });

  it('passes the editor\'s own validation, so the example is a model of a correct question', () => {
    for (const type of QUESTION_TYPES) expect(validateDraft({ ...exampleDraft(type), areaId: '1' }), type).toEqual({});
  });
});
