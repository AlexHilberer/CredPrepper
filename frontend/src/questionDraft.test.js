import { describe, expect, it } from 'vitest';
import { draftToQuestion, draftToSubmission, emptyDraft, insertAt, nextId, questionToDraft, removePlaceholder, validateDraft } from './questionDraft.js';

function draft(overrides) {
  return { ...emptyDraft(), areaId: '7', stem: 'What?', ...overrides };
}

describe('helpers', () => {
  it('picks the next free id', () => {
    expect(nextId('blank', [{ id: 'blank_1' }, { id: 'blank_2' }])).toBe('blank_3');
    expect(nextId('blank', [{ id: 'blank_2' }])).toBe('blank_3');
  });

  it('inserts and removes placeholders', () => {
    expect(insertAt('az  --name', 3, '{{verb}}')).toBe('az {{verb}} --name');
    expect(removePlaceholder('az {{verb}} x', 'verb')).toBe('az  x');
  });
});

describe('draftToSubmission', () => {
  it('turns ticked choices into answer labels', () => {
    const choices = [{ text: 'Yes', isCorrect: false }, { text: 'No', isCorrect: true }, { text: 'Maybe', isCorrect: true }];
    expect(draftToSubmission(draft({ choices }))).toEqual({
      type: 'multiple_choice', area_id: 7, stem: 'What?', explanation: '', answer_text: '',
      payload: { choices: [{ text: 'Yes' }, { text: 'No' }, { text: 'Maybe' }], answers: ['B', 'C'] },
      panel_id: null, new_panel: null,
    });
  });

  it('sends dropdown answers as option text and the template only for template layouts', () => {
    const dropdown = { layout: 'code', template: 'az {{blank_1}}', blanks: [{ id: 'blank_1', label: '', options: ['create', 'delete'], answerIndex: 1 }] };
    expect(draftToSubmission(draft({ type: 'dropdown', dropdown })).payload).toEqual({
      template: 'az {{blank_1}}', templateMode: 'code', blanks: [{ id: 'blank_1', label: '', options: ['create', 'delete'], answer: 'delete' }],
    });
    expect(draftToSubmission(draft({ type: 'dropdown', dropdown: { ...dropdown, layout: 'rows' } })).payload.template).toBe('');
  });

  it('sends drag and drop answers as item text', () => {
    const dragDrop = { layout: 'rows', template: 'ignored', items: ['A', 'B'], slots: [{ id: 'target_1', label: 'First', answerIndex: 1 }], reuse: true };
    expect(draftToSubmission(draft({ type: 'drag_drop', dragDrop })).payload).toEqual({
      template: '', templateMode: '', items: ['A', 'B'], reuse: true, slots: [{ id: 'target_1', label: 'First', answer: 'B' }],
    });
  });

  it('only sends the answer text and panel that apply', () => {
    const body = draftToSubmission(draft({ type: 'answer_reveal', answerText: 'It is B', panelMode: 'existing', panelId: '3' }));
    expect([body.answer_text, body.panel_id, body.new_panel, body.payload]).toEqual(['It is B', '3', null, {}]);
    const withNewPanel = draftToSubmission(draft({ answerText: 'unused', panelMode: 'new', newPanel: { kind: 'scenario', title: 'S', markdown: 'M' } }));
    expect([withNewPanel.answer_text, withNewPanel.panel_id, withNewPanel.new_panel]).toEqual(['', null, { kind: 'scenario', title: 'S', markdown: 'M' }]);
  });
});

describe('draftToQuestion', () => {
  const exam = { areas: [{ id: 7, name: 'Compute' }], panels: [{ id: 3, kind: 'case_study', title: 'Contoso' }] };

  it('builds a preview question with labels, columns and area name', () => {
    const question = draftToQuestion(draft({ type: 'statements', statements: [{ text: 'Sky is blue', answer: 'Yes' }] }), exam);
    expect([question.area, question.status, question.payload.columns]).toEqual(['Compute', 'Unverified', ['Yes', 'No']]);
    expect(draftToQuestion(draft({}), exam).payload.choices[1]).toEqual({ label: 'B', text: '' });
  });

  it('shows the chosen existing panel', () => {
    expect(draftToQuestion(draft({ panelMode: 'existing', panelId: '3' }), exam).panel.title).toBe('Contoso');
  });
});

describe('validateDraft', () => {
  it('requires area, stem and a correct choice', () => {
    const errors = validateDraft({ ...emptyDraft() });
    expect(errors.area_id && errors.stem && errors['payload.answers'] && errors['payload.choices.0.text']).toBeTruthy();
  });

  it('accepts a complete multiple choice question', () => {
    const choices = [{ text: 'Yes', isCorrect: true }, { text: 'No', isCorrect: false }];
    expect(validateDraft(draft({ choices }))).toEqual({});
  });

  it('checks dropdown templates against their blanks', () => {
    const dropdown = { layout: 'code', template: 'az {{blank_2}}', blanks: [{ id: 'blank_1', label: '', options: ['a', 'b'], answerIndex: 0 }] };
    expect(Object.keys(validateDraft(draft({ type: 'dropdown', dropdown })))).toEqual(['payload.template']);
  });

  it('flags reused drag and drop items unless reuse is allowed', () => {
    const slots = [{ id: 'target_1', label: 'A', answerIndex: 0 }, { id: 'target_2', label: 'B', answerIndex: 0 }];
    const dragDrop = { layout: 'rows', template: '', items: ['x', 'y'], slots, reuse: false };
    expect(Object.keys(validateDraft(draft({ type: 'drag_drop', dragDrop })))).toEqual(['payload.slots']);
    expect(validateDraft(draft({ type: 'drag_drop', dragDrop: { ...dragDrop, reuse: true } }))).toEqual({});
  });

  it('requires the new panel content and the hotspot answer', () => {
    const errors = validateDraft(draft({ type: 'answer_reveal', panelMode: 'new' }));
    expect(Object.keys(errors).sort()).toEqual(['answer_text', 'new_panel.markdown', 'new_panel.title']);
  });
});

describe('questionToDraft', () => {
  const base = { area_id: 7, stem: 'Q?', explanation: 'Because.', answer_text: '', panel: null };
  const empty = { choices: [], answers: [], blanks: [], statements: [], columns: [], slots: [], items: [], template: '', templateMode: '', reuse: false };
  const roundTrip = question => draftToSubmission(questionToDraft({ ...base, ...question, payload: { ...empty, ...question.payload } }));

  it('round-trips multiple choice', () => {
    const payload = { choices: [{ label: 'A', text: 'Yes' }, { label: 'B', text: 'No' }], answers: ['B'] };
    expect(roundTrip({ type: 'multiple_choice', payload })).toMatchObject({
      area_id: 7, stem: 'Q?', explanation: 'Because.', payload: { choices: [{ text: 'Yes' }, { text: 'No' }], answers: ['B'] },
    });
  });

  it('round-trips a code template dropdown and treats a template without mode as prose', () => {
    const blanks = [{ id: 'verbName', label: '', options: ['create', 'delete'], answer: 'delete' }];
    expect(roundTrip({ type: 'dropdown', payload: { blanks, template: 'az {{verbName}}', templateMode: 'code' } }).payload)
      .toEqual({ template: 'az {{verbName}}', templateMode: 'code', blanks });
    expect(roundTrip({ type: 'dropdown', payload: { blanks, template: 'az {{verbName}}' } }).payload.templateMode).toBe('prose');
  });

  it('round-trips drag and drop rows even when the source claims a code mode', () => {
    const payload = { items: ['A', 'B'], slots: [{ id: 'all-products', label: '', answer: 'B', group: '', index: 0 }], reuse: true, templateMode: 'code' };
    expect(roundTrip({ type: 'drag_drop', payload }).payload).toEqual({
      template: '', templateMode: '', items: ['A', 'B'], reuse: true, slots: [{ id: 'all-products', label: '', answer: 'B' }],
    });
  });

  it('keeps custom statement columns and the linked panel', () => {
    const payload = { statements: [{ text: 'S', answer: 'Configure' }], columns: ['Configure', 'Not configured'] };
    const body = roundTrip({ type: 'statements', payload, panel: { id: 3, kind: 'case_study', title: 'Contoso' } });
    expect([body.payload, body.panel_id]).toEqual([{ statements: [{ text: 'S', answer: 'Configure' }], columns: ['Configure', 'Not configured'] }, '3']);
  });

  it('round-trips the hotspot answer', () => {
    expect(roundTrip({ type: 'answer_reveal', answer_text: '![x](/media/a.png)' }).answer_text).toBe('![x](/media/a.png)');
  });
});
