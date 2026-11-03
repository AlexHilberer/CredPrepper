import { describe, expect, it } from 'vitest';
import { shuffleQuestion } from './shuffleOptions.js';

const choice = { id: 'x.1', type: 'multiple_choice', payload: { choices: ['One', 'Two', 'Three', 'Four', 'Five'].map((text, index) => ({ label: 'ABCDE'[index], text })), answers: ['B', 'D'] } };

describe('shuffleQuestion', () => {
  it('keeps the correct choices correct after mixing and relabelling', () => {
    const mixed = shuffleQuestion(choice, 3).payload;
    expect(mixed.choices.map(item => item.label)).toEqual(['A', 'B', 'C', 'D', 'E']);
    expect(mixed.answers.map(label => mixed.choices.find(item => item.label === label).text).sort()).toEqual(['Four', 'Two']);
  });

  it('is repeatable for one seed and differs between seeds', () => {
    expect(shuffleQuestion(choice, 3)).toEqual(shuffleQuestion(choice, 3));
    const orders = new Set([1, 2, 3, 4, 5, 6].map(seed => shuffleQuestion(choice, seed).payload.choices.map(item => item.text).join()));
    expect(orders.size).toBeGreaterThan(1);
  });

  it('leaves choices alone when they point at each other', () => {
    const pointing = { ...choice, payload: { ...choice.payload, choices: [...choice.payload.choices.slice(0, 4), { label: 'E', text: 'All of the above' }] } };
    expect(shuffleQuestion(pointing, 3).payload).toBe(pointing.payload);
  });

  it('mixes dropdown options, drag items and statements but not blanks, slots or columns', () => {
    const dropdown = { id: 'x.2', type: 'dropdown', payload: { blanks: [{ id: 'b', options: ['a', 'b', 'c', 'd', 'e', 'f'], answer: 'c' }] } };
    const mixed = shuffleQuestion(dropdown, 1).payload.blanks[0];
    expect([...mixed.options].sort()).toEqual(['a', 'b', 'c', 'd', 'e', 'f']);
    expect(mixed.answer).toBe('c');
    const drag = { id: 'x.3', type: 'drag_drop', payload: { items: ['1', '2', '3', '4', '5'], slots: [{ id: 's', answer: '2' }] } };
    expect(shuffleQuestion(drag, 1).payload.slots).toBe(drag.payload.slots);
    const statements = { id: 'x.4', type: 'statements', payload: { columns: ['Yes', 'No'], statements: [1, 2, 3, 4, 5].map(n => ({ text: `s${n}`, answer: 'Yes' })) } };
    expect(shuffleQuestion(statements, 1).payload.columns).toBe(statements.payload.columns);
    expect(shuffleQuestion({ id: 'x.5', type: 'answer_reveal', payload: {} }, 1).payload).toEqual({});
  });
});
