import { describe, expect, it } from 'vitest';
import { emptyDraft } from '../../../domain/question/draftConvert.js';
import { applyProposal } from './helperApply.js';

const choiceQuestion = {
  type: 'multiple_choice',
  stem: 'Which service stores blobs?',
  explanation: 'Blobs live in Blob Storage.',
  answer_text: '',
  payload: {
    choices: [
      { label: 'A', text: 'Blob Storage' },
      { label: 'B', text: 'Queue Storage' },
    ],
    answers: ['A'],
  },
  area_id: 2,
};

describe('applyProposal', () => {
  it('puts a proposed multiple choice question into the draft', () => {
    const draft = applyProposal(emptyDraft(), choiceQuestion);
    expect(draft.type).toBe('multiple_choice');
    expect(draft.stem).toBe('Which service stores blobs?');
    expect(draft.explanation).toBe('Blobs live in Blob Storage.');
    expect(draft.choices).toEqual([
      { text: 'Blob Storage', isCorrect: true },
      { text: 'Queue Storage', isCorrect: false },
    ]);
    expect(draft.areaId).toBe('2');
  });

  it('keeps the area and the case study or scenario the draft already had', () => {
    const before = {
      ...emptyDraft(),
      areaId: '7',
      panelMode: 'existing',
      panelId: 'p1',
      newPanel: { kind: 'scenario', title: 'T', markdown: 'M' },
    };
    const draft = applyProposal(before, { ...choiceQuestion, area_id: null });
    expect(draft.areaId).toBe('7');
    expect([draft.panelMode, draft.panelId, draft.newPanel.title]).toEqual(['existing', 'p1', 'T']);
  });

  it('turns a dropdown, a statements grid and a drag and drop question into draft fields', () => {
    const dropdown = applyProposal(emptyDraft(), {
      type: 'dropdown',
      stem: 'Pick',
      payload: { blanks: [{ id: 'b1', label: 'Tier', options: ['Hot', 'Cool'], answer: 'Cool' }] },
    });
    expect(dropdown.dropdown.blanks[0]).toMatchObject({ id: 'b1', options: ['Hot', 'Cool'], answerIndex: 1 });
    const statements = applyProposal(emptyDraft(), {
      type: 'statements',
      stem: 'Decide',
      payload: { statements: [{ text: 'Sky is blue', answer: 'Yes' }], columns: [] },
    });
    expect(statements.statements).toEqual([{ text: 'Sky is blue', answer: 'Yes' }]);
    const dragDrop = applyProposal(emptyDraft(), {
      type: 'drag_drop',
      stem: 'Match',
      payload: { items: ['x', 'y'], slots: [{ id: 's1', label: 'First', answer: 'y' }] },
    });
    expect(dragDrop.dragDrop.slots[0]).toMatchObject({ id: 's1', answerIndex: 1 });
  });
});
