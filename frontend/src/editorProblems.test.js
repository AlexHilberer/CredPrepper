import { describe, expect, it } from 'vitest';
import { problemList, problemsIn, sectionStatus } from './editorProblems.js';

const only = (key, message = 'bad') => problemList({ [key]: message })[0];

describe('problemList', () => {
  it('names the plain fields and points at their ids', () => {
    expect(only('area_id')).toMatchObject({ label: 'Area', id: 'editor-area', section: 1 });
    expect(only('stem')).toMatchObject({ label: 'Question text', id: 'editor-stem', section: 1 });
    expect(only('answer_text')).toMatchObject({ label: 'Answer', id: 'editor-answer', section: 2 });
    expect(only('explanation')).toMatchObject({ id: 'editor-explanation', section: 3 });
  });

  it('maps the context keys', () => {
    expect(only('panel_id')).toMatchObject({ id: 'editor-panel-id', section: 4 });
    expect(only('new_panel.title')).toMatchObject({ id: 'editor-panel-title', section: 4 });
    expect(only('new_panel.markdown')).toMatchObject({ id: 'editor-panel-text', section: 4 });
  });

  it('maps choices', () => {
    expect(only('payload.choices.2.text')).toMatchObject({
      label: 'Choice C: text',
      id: 'editor-choice-2',
      section: 2,
    });
    expect(only('payload.answers')).toMatchObject({ id: 'editor-choice-0-correct' });
    expect(only('payload.choices').id).toBe('editor-choice-0');
  });

  it('maps dropdown blanks to human text and the first control', () => {
    expect(only('payload.blanks.1.options')).toMatchObject({
      label: 'Dropdown 2: options',
      id: 'editor-blank-1-option-0',
    });
    expect(only('payload.blanks.0.answer')).toMatchObject({
      label: 'Dropdown 1: correct option',
      id: 'editor-blank-0-answer-0',
    });
    expect(only('payload.blanks.2.label')).toMatchObject({ label: 'Dropdown 3: label', id: 'editor-blank-2-label' });
    expect(only('payload.blanks.0.id').id).toBe('editor-blank-0-label');
    expect(only('payload.template')).toMatchObject({ label: 'Template', id: 'editor-template' });
  });

  it('maps drag and drop', () => {
    expect(only('payload.items')).toMatchObject({ label: 'Items', id: 'editor-item-0' });
    expect(only('payload.slots.0.answer')).toMatchObject({
      label: 'Target 1: correct item',
      id: 'editor-slot-0-answer',
    });
    expect(only('payload.slots.3.label')).toMatchObject({ label: 'Target 4: label', id: 'editor-slot-3-label' });
    expect(only('payload.slots').id).toBe('editor-slot-0-answer');
  });

  it('maps statements', () => {
    expect(only('payload.statements.1.text')).toMatchObject({ label: 'Statement 2: text', id: 'editor-statement-1' });
    expect(only('payload.statements.0.answer').id).toBe('editor-statement-0');
  });

  it('keeps the server message of a form-level error and unknown keys without an id', () => {
    expect(only('form', 'Server said no')).toMatchObject({ label: 'Server said no', id: null, section: null });
    expect(only('mystery')).toMatchObject({ label: 'mystery', id: null, section: null });
  });

  it('lists problems in section order', () => {
    const keys = problemList({ 'new_panel.title': 'a', 'payload.items': 'b', stem: 'c', form: 'd' }).map(
      problem => problem.key,
    );
    expect(keys).toEqual(['stem', 'payload.items', 'new_panel.title', 'form']);
  });
});

describe('problemsIn', () => {
  it('keeps one section', () => {
    expect(problemsIn(problemList({ stem: 'a', explanation: 'b' }), 3)).toHaveLength(1);
  });
});

describe('sectionStatus', () => {
  it('prefers problems, then done, then optional, then required', () => {
    expect(sectionStatus({ problemCount: 2, isDone: true })).toEqual({ label: '2 problems', tone: 'danger' });
    expect(sectionStatus({ problemCount: 1 }).label).toBe('1 problem');
    expect(sectionStatus({ problemCount: 0, isDone: true, isOptional: true }).label).toBe('Done');
    expect(sectionStatus({ problemCount: 0, isOptional: true }).label).toBe('Optional');
    expect(sectionStatus({ problemCount: 0 }).label).toBe('Required');
  });
});
